"""Lakehouse side of `make smoke-stream` (Phase 2): svc_stream least privilege, and what the stream wrote.

    docker compose -f infra/docker-compose.yml run --rm tools python infra/smoke_stream.py

Checks, each PASS or FAIL (exit 1 on any FAIL); the batch tables named below exist after one `make run`:
  1. svc_stream reads bronze.match_events and gold.match_live (its two tables)
  2. svc_stream is denied: READ of a batch table in bronze, silver, gold, ops; LIST of gold; CREATE in every namespace;
     DROP of its own bronze table (no TABLE_DROP)
  3. svc_bi reads gold.match_live (Superset may show it) and is denied bronze.match_events
  then, once a season has been replayed:
  4. bronze.match_events: no Kafka offset twice (exactly once into bronze)
  5. gold.match_live: one row per (season, team); per season, matches played = 2 x distinct match_id in bronze, however
     many times the season was sent; equal to the same SQL (events.match_live_sql) run here by DuckDB on bronze
  6. every streamed match is in silver.fact_match with the same score (read as svc_transform)
  7. a complete season (380 matches): points and goal difference = the end-of-season columns of the landed file
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, "/opt/starter")
from orchestration.lakehouse import connect  # noqa: E402
from pipelines.common import paths  # noqa: E402
from pipelines.streaming import events as ev  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from smoke import check, denied, results  # noqa: E402

BRONZE, GOLD = "lake." + ".".join(ev.BRONZE_TABLE), "lake." + ".".join(ev.GOLD_TABLE)
OTHERS = {"bronze": "zenodo_matches_raw", "silver": "fact_match", "gold": "bq4_home_table", "ops": "pipeline_runs"}
NAMESPACES = ["bronze", "silver", "gold_staging", "gold", "quarantine", "ops"]


def count(con, sql: str):
    return con.execute(sql).fetchone()[0]


def end_of_season(season: str) -> pd.DataFrame | None:
    """Points and goal difference per team after the last round, as the Zenodo file states them (Season*Home/Away)."""
    files = sorted((paths.data_dir() / "landing" / "DS-01").glob("ingest_date=*/EPL_Match_Data_2000_2026.csv"))
    if not files:
        return None
    raw = pd.read_csv(files[-1], dtype={"Season": str})
    raw = raw[raw.Season.str.zfill(4) == ev.season_code(season)]
    sides = [raw[[f"{s}Team", f"SeasonPoints{s}", f"SeasonGD{s}"]].set_axis(["team", "points", "goal_diff"], axis=1)
             for s in ("Home", "Away")]
    return pd.concat(sides).drop_duplicates().astype({"points": int, "goal_diff": int})


def main() -> int:
    stream, bi = connect("svc_stream"), connect("svc_bi")

    # 1. its own tables
    for t in (BRONZE, GOLD):
        try:
            check(f"svc_stream reads {t[5:]}", True, f"{count(stream, f'SELECT count(*) FROM {t}')} rows")
        except Exception as e:                   # noqa: BLE001
            check(f"svc_stream reads {t[5:]}", False, str(e)[:160])

    # 2. nothing else
    for ns, name in OTHERS.items():
        check(f"svc_stream denied READ on {ns}.{name}", *denied(stream, f"SELECT count(*) FROM lake.{ns}.{name}"))
    check("svc_stream denied LIST of gold", *denied(stream, "SHOW TABLES FROM lake.gold"))
    for ns in NAMESPACES:
        check(f"svc_stream denied CREATE in {ns}", *denied(stream, f"CREATE TABLE lake.{ns}.smoke_stream (x INTEGER)"))
    check("svc_stream denied DROP of bronze.match_events", *denied(stream, f"DROP TABLE {BRONZE}"))

    # 3. svc_bi
    try:
        check("svc_bi reads gold.match_live", True, f"{count(bi, f'SELECT count(*) FROM {GOLD}')} rows")
    except Exception as e:                       # noqa: BLE001
        check("svc_bi reads gold.match_live", False, str(e)[:160])
    check("svc_bi denied READ on bronze.match_events", *denied(bi, f"SELECT count(*) FROM {BRONZE}"))

    # 4-7. data, once something was replayed
    n = count(stream, f"SELECT count(*) FROM {BRONZE}")
    if n == 0:
        print("note: bronze.match_events is empty: `make replay SEASON=2020-21`, then rerun for the data checks")
    else:
        dup = count(stream, f"SELECT count(*) FROM (SELECT _kafka_topic, _kafka_partition, _kafka_offset FROM {BRONZE} "
                            "GROUP BY ALL HAVING count(*) > 1)")
        sent = stream.execute(f"SELECT count(DISTINCT _run_id) FROM {BRONZE}").fetchone()[0]
        check("bronze.match_events: each Kafka offset once", dup == 0,
              f"{n} rows from {sent} replay run(s), {dup} offsets twice")

        gold = stream.execute(f"SELECT * FROM {GOLD}").df()
        keys = gold.groupby(list(ev.GOLD_KEY)).size()
        check("gold.match_live: one row per (season, team)", bool((keys == 1).all()),
              f"{len(gold)} rows, {gold.season_id.nunique()} season(s)")
        per = stream.execute(f"SELECT season_id, count(*) AS rows, count(DISTINCT match_id) AS matches "
                             f"FROM {BRONZE} GROUP BY season_id ORDER BY season_id").df()
        played = gold.groupby("season_id").played.sum()
        bad = [r.season_id for r in per.itertuples() if played.get(r.season_id, 0) != 2 * r.matches]
        check("gold.match_live counts each match once", not bad,
              "; ".join(f"{r.season_id}: bronze {r.rows} rows, {r.matches} matches, played {played.get(r.season_id, 0)} "
                        f"= 2 x {r.matches}" for r in per.itertuples()))
        again = stream.execute(ev.match_live_sql(BRONZE, list(per.season_id))).df()
        cols = [c for c, _ in ev.GOLD_COLUMNS if c in again.columns]
        a = gold[cols].sort_values(list(ev.GOLD_KEY)).reset_index(drop=True)
        b = again[cols].sort_values(list(ev.GOLD_KEY)).reset_index(drop=True)
        a["last_match_date"], b["last_match_date"] = (pd.to_datetime(x.last_match_date) for x in (a, b))
        same = a.astype(str).equals(b.astype(str))
        check("gold.match_live = match_live_sql on bronze (Spark vs DuckDB)", same, f"{len(a)} rows, {len(cols)} columns")

        transform = connect("svc_transform")
        try:
            miss = count(transform, f"""SELECT count(*) FROM (SELECT DISTINCT match_id, home_goals, away_goals FROM {BRONZE}) s
                         ANTI JOIN lake.silver.fact_match f USING (match_id, home_goals, away_goals)""")
            check("every streamed match is in silver.fact_match, same score", miss == 0, f"{miss} not found")
        except Exception as e:                   # noqa: BLE001
            check("every streamed match is in silver.fact_match, same score", False, f"run `make run` first: {str(e)[:100]}")

        for r in per.itertuples():
            if r.matches != 380:
                print(f"note: {r.season_id} has {r.matches}/380 matches in bronze: end-of-season check skipped")
                continue
            ref = end_of_season(r.season_id)
            got = gold[gold.season_id == r.season_id][["team", "points", "goal_diff"]]
            m = got.merge(ref, on="team", suffixes=("", "_file"), how="outer")
            ok = m[(m.points == m.points_file) & (m.goal_diff == m.goal_diff_file)]
            off = m.drop(ok.index)
            check(f"{r.season_id} final table = the file's end-of-season points and goal difference", off.empty,
                  f"{len(ok)}/{len(m)} teams" + ("" if off.empty else f"; differ: {off.to_dict('records')[:3]}"))
        top = gold.sort_values(["season_id", "position"]).groupby("season_id").head(3)
        for row in top.itertuples():
            print(f"      {row.season_id} #{row.position} {row.team}: {row.played} played, {row.points} pts, "
                  f"GD {row.goal_diff:+d}, last match {str(row.last_match_date)[:10]}")

    bad = [r for r in results if not r[1]]
    print(f"\nsmoke-stream (lakehouse): {len(results) - len(bad)}/{len(results)} PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
