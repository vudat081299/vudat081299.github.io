"""Pure parts of the stream: CSV row -> match event, the JSON contract check, table schemas, the running-table SQL.

Standard library only: the Spark image (Python 3.10, no pandas) imports this module, and so do the offline tests.

    season_events(csv, "2020-21", run_id)   one event per match of the season, in kickoff order
    by_date(events)                         [(match_date, [events])] for the replay, one Kafka flush per date
    message_error(value, schema)            None, or why the message breaks contracts/schemas/match_event.schema.json
    match_live_sql(events, seasons)         the running table of those seasons from bronze rows (Spark SQL and DuckDB)

match_id is built exactly as pipelines/transform/silver.py builds it (tests/streaming/test_events.py checks it on samples/),
so a streamed match joins silver.fact_match.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
from itertools import groupby
from pathlib import Path
from zoneinfo import ZoneInfo

from pipelines.common.teams import team_id

TOPIC = "epl.match.events.v1"
DLQ_TOPIC = "epl.dlq.v1"
SOURCE_ID = "DS-01"
SCHEMA_VERSION = "match_event.v1"
CONTRACT = Path(__file__).resolve().parents[2] / "contracts" / "schemas" / "match_event.schema.json"
LONDON = ZoneInfo("Europe/London")

# Iceberg tables of the stream, created by infra/polaris/bootstrap.py --stream (svc_stream may not create tables).
# (column, Iceberg type); every column optional. job.py casts its DataFrames to these, in this order.
BRONZE_TABLE = ("bronze", "match_events")
BRONZE_COLUMNS = [
    ("event_id", "string"), ("event_type", "string"), ("match_id", "string"), ("season_id", "string"),
    ("round", "int"), ("match_date", "date"), ("kickoff_ts", "timestamptz"),
    ("home_team", "string"), ("away_team", "string"), ("home_team_id", "string"), ("away_team_id", "string"),
    ("home_goals", "int"), ("away_goals", "int"),
    ("_source_id", "string"), ("_event_ts", "timestamptz"), ("_produced_at", "timestamptz"), ("_run_id", "string"),
    ("_schema_version", "string"), ("_kafka_topic", "string"), ("_kafka_partition", "int"), ("_kafka_offset", "long"),
    ("_kafka_ts", "timestamptz"), ("_stream_query_id", "string"), ("_stream_batch_id", "long"),
    ("_ingested_at", "timestamptz"),
]
BRONZE_PARTITION = "season_id"          # identity: a replay touches one season, the running table reads one season
GOLD_TABLE = ("gold", "match_live")
GOLD_COLUMNS = [
    ("season_id", "string"), ("position", "int"), ("team", "string"), ("team_id", "string"),
    ("played", "int"), ("won", "int"), ("drawn", "int"), ("lost", "int"),
    ("goals_for", "int"), ("goals_against", "int"), ("goal_diff", "int"), ("points", "int"),
    ("last_match_date", "date"), ("updated_at", "timestamptz"),
    ("_stream_query_id", "string"), ("_stream_batch_id", "long"),
]
GOLD_KEY = ("season_id", "team")
STREAM_TABLES = (".".join(BRONZE_TABLE), ".".join(GOLD_TABLE))


# ---------------------------------------------------------------- CSV row -> event
def season_code(season_id: str) -> str:
    """'2020-21' -> '2021', the Season column of the Zenodo file (inverse of calendar.season_id)."""
    if not re.fullmatch(r"\d{4}-\d{2}", season_id):
        raise ValueError(f"season {season_id!r}: expected YYYY-YY, e.g. 2020-21")
    return season_id[2:4] + season_id[5:7]


def season_id(code: str) -> str:
    """Same as pipelines.common.calendar.season_id, which needs pandas: '0001' -> '2000-01'."""
    code = str(code).zfill(4)
    return f"{2000 + int(code[:2])}-{code[2:]}"


def iso_z(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now_z() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def kickoff_utc(year: int, month: int, day: int, time: str) -> str | None:
    """Local London kickoff -> UTC, as silver.py does (a time like '18:30:' is read as 18:30, DQ-108)."""
    m = re.match(r"^\s*(\d{1,2}):(\d{2})", time or "")
    if not m:
        return None
    local = dt.datetime(year, month, day, int(m[1]), int(m[2]), tzinfo=LONDON)
    return iso_z(local)


def match_event(row: dict, run_id: str, produced_at: str | None = None) -> dict:
    """One raw CSV row (strings, as csv.DictReader gives them) -> the message value. Only the score and who played:
    no referee, manager or attendance."""
    y, mo, d = int(row["Year"]), int(row["Month"]), int(row["Day"])
    sid = season_id(row["Season"])
    rnd = int(float(row["Round"]))
    home, away = row["HomeTeam"], row["AwayTeam"]
    mid = f"{sid}_{rnd:02d}_{team_id(home)}_{team_id(away)}"
    kickoff = kickoff_utc(y, mo, d, row.get("Time", ""))
    return {
        "schema_version": SCHEMA_VERSION, "event_id": f"{mid}:full_time", "event_type": "full_time",
        "match_id": mid, "season_id": sid, "round": rnd, "match_date": f"{y:04d}-{mo:02d}-{d:02d}",
        "kickoff_ts": kickoff, "home_team": home, "away_team": away,
        "home_team_id": team_id(home), "away_team_id": team_id(away),
        "home_goals": int(float(row["HomeGoal"])), "away_goals": int(float(row["AwayGoal"])),
        "_source_id": SOURCE_ID,
        # event time = kickoff as the source gives it (the file has no final-whistle time); date only if no time
        "_event_ts": kickoff or f"{y:04d}-{mo:02d}-{d:02d}T00:00:00Z",
        "_produced_at": produced_at or now_z(),
        "_run_id": run_id,
    }


def season_events(csv_path: Path, season: str, run_id: str) -> list[dict]:
    code = season_code(season)
    with Path(csv_path).open(newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["Season"].zfill(4) == code]
    events = [match_event(r, run_id) for r in rows]
    return sorted(events, key=lambda e: (e["match_date"], e["kickoff_ts"] or "", e["match_id"]))


def by_date(events: list[dict]) -> list[tuple[str, list[dict]]]:
    events = sorted(events, key=lambda e: (e["match_date"], e["kickoff_ts"] or "", e["match_id"]))
    return [(d, list(g)) for d, g in groupby(events, key=lambda e: e["match_date"])]


# ---------------------------------------------------------------- contract
def load_contract() -> dict:
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


_TYPES = {"string": lambda v: isinstance(v, str), "null": lambda v: v is None,
          "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
          "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
          "boolean": lambda v: isinstance(v, bool), "object": lambda v: isinstance(v, dict)}
SUPPORTED = {"type", "const", "enum", "minimum", "maximum", "minLength", "pattern"}


def validate(obj, schema: dict) -> list[str]:
    """Strict JSON Schema subset for a JSON object: top-level type, required, additionalProperties: false, and per
    property type, const, enum, minimum, maximum, minLength, pattern. '3' is not an integer here (unlike the CSV check)."""
    if not isinstance(obj, dict):
        return [f"value is {type(obj).__name__}, not an object"]
    out = [f"{k}: missing" for k in schema.get("required", []) if k not in obj]
    props = schema.get("properties", {})
    if schema.get("additionalProperties") is False:
        out += [f"{k}: not in the contract" for k in obj if k not in props]
    for k, rule in props.items():
        if k not in obj:
            continue
        v = obj[k]
        types = rule.get("type")
        if types is not None:
            types = [types] if isinstance(types, str) else types
            if not any(_TYPES[t](v) for t in types):
                out.append(f"{k}: {v!r} is not {' or '.join(types)}")
                continue
        if "const" in rule and v != rule["const"]:
            out.append(f"{k}: {v!r} != {rule['const']!r}")
        if "enum" in rule and v not in rule["enum"]:
            out.append(f"{k}: {v!r} not in {rule['enum']}")
        if v is None:
            continue
        if "minimum" in rule and v < rule["minimum"]:
            out.append(f"{k}: {v!r} < {rule['minimum']}")
        if "maximum" in rule and v > rule["maximum"]:
            out.append(f"{k}: {v!r} > {rule['maximum']}")
        if "minLength" in rule and len(v.strip()) < rule["minLength"]:
            out.append(f"{k}: empty")
        if "pattern" in rule and not re.search(rule["pattern"], v):
            out.append(f"{k}: {v!r} does not match {rule['pattern']}")
    return out


def message_error(value, schema: dict) -> str | None:
    """None when the Kafka value (bytes or str) is a JSON object that keeps the contract; otherwise the reason."""
    if value is None:
        return "empty value"
    try:
        obj = json.loads(value.decode("utf-8") if isinstance(value, (bytes, bytearray)) else value)
    except (UnicodeDecodeError, ValueError) as e:
        return f"not JSON: {str(e)[:80]}"
    errs = validate(obj, schema)
    return "; ".join(errs)[:500] if errs else None


def bad_messages(n: int, run_id: str) -> list[tuple[str, bytes]]:
    """(key, value) pairs that break the contract on purpose, to show the DLQ: `make replay BAD=3`."""
    good = match_event({"Season": "2021", "Year": "2020", "Month": "9", "Day": "12", "Time": "12:30", "Round": "1.0",
                        "HomeTeam": "Fulham", "AwayTeam": "Arsenal", "HomeGoal": "0", "AwayGoal": "3"}, run_id)
    kinds = [b"{not json",
             json.dumps({**good, "home_goals": -1}).encode(),
             json.dumps({k: v for k, v in good.items() if k != "away_goals"}).encode(),
             json.dumps({**good, "home_goals": "0"}).encode()]
    return [(f"bad-{run_id}-{i}", kinds[i % len(kinds)]) for i in range(n)]


# ---------------------------------------------------------------- running table (gold.match_live)
def match_live_sql(events: str, seasons: list[str]) -> str:
    """Running league table per (season, team) from the bronze rows of `seasons`. One row per match counts: the
    newest event of a match_id wins (a replay sent twice, or a corrected score, does not count twice). Runs unchanged
    in Spark SQL (job.py) and DuckDB (tests, smoke). Order: points, goal difference, goals for, then team name
    (the league breaks the last ties head-to-head; not done here)."""
    if not seasons or not all(re.fullmatch(r"\d{4}-\d{2}", s) for s in seasons):
        raise ValueError(f"seasons {seasons!r}")
    in_list = ", ".join(f"'{s}'" for s in sorted(set(seasons)))
    return f"""
WITH ranked AS (
  SELECT e.*, ROW_NUMBER() OVER (PARTITION BY match_id ORDER BY _ingested_at DESC, _kafka_offset DESC) AS rn
  FROM {events} e WHERE season_id IN ({in_list})
),
latest AS (SELECT * FROM ranked WHERE rn = 1),
sides AS (
  SELECT season_id, home_team AS team, home_team_id AS team_id, match_date, home_goals AS gf, away_goals AS ga FROM latest
  UNION ALL
  SELECT season_id, away_team AS team, away_team_id AS team_id, match_date, away_goals AS gf, home_goals AS ga FROM latest
),
agg AS (
  SELECT season_id, team, team_id,
         CAST(COUNT(*) AS INT) AS played,
         CAST(SUM(CASE WHEN gf > ga THEN 1 ELSE 0 END) AS INT) AS won,
         CAST(SUM(CASE WHEN gf = ga THEN 1 ELSE 0 END) AS INT) AS drawn,
         CAST(SUM(CASE WHEN gf < ga THEN 1 ELSE 0 END) AS INT) AS lost,
         CAST(SUM(gf) AS INT) AS goals_for,
         CAST(SUM(ga) AS INT) AS goals_against,
         CAST(SUM(gf) - SUM(ga) AS INT) AS goal_diff,
         CAST(SUM(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) AS INT) AS points,
         MAX(match_date) AS last_match_date
  FROM sides GROUP BY season_id, team, team_id
)
SELECT season_id,
       CAST(ROW_NUMBER() OVER (PARTITION BY season_id
                               ORDER BY points DESC, goal_diff DESC, goals_for DESC, team) AS INT) AS position,
       team, team_id, played, won, drawn, lost, goals_for, goals_against, goal_diff, points, last_match_date
FROM agg"""


# ---------------------------------------------------------------- Spark checkpoint (lag, status)
def checkpoint_offsets(checkpoint: Path, batch_id: int | None = None,
                       committed: bool = False) -> tuple[int, dict[int, int]] | None:
    """(batch id, {partition: next offset}) of one micro-batch of TOPIC, from the Spark checkpoint; None if there is none.
    batch_id None = the newest planned batch (offsets/), or with committed=True the newest finished one (commits/).
    offsets/<id> is 'v1', a metadata line, then one JSON line per source: {"epl.match.events.v1": {"0": 125, ...}}."""
    cp = Path(checkpoint)
    if batch_id is None:
        d = cp / ("commits" if committed else "offsets")
        ids = sorted(int(p.name) for p in d.iterdir() if p.name.isdigit()) if d.exists() else []
        if not ids:
            return None
        batch_id = ids[-1]
    f = cp / "offsets" / str(batch_id)
    if not f.exists():
        return None
    for line in f.read_text().splitlines()[2:]:
        src = json.loads(line)
        if TOPIC in src:
            return batch_id, {int(p): int(o) for p, o in src[TOPIC].items()}
    return batch_id, {}


def lag(end_offsets: dict[int, int], done: dict[int, int]) -> int:
    """Messages in the topic that the stream has not planned yet: sum over partitions of high watermark - next offset."""
    return sum(max(hi - done.get(p, 0), 0) for p, hi in end_offsets.items())
