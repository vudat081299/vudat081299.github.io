"""Phase 2 pure parts (pipelines/streaming/events.py): the replay's messages, the JSON contract, the running table, the
Spark checkpoint. Offline: samples/ and hand-made events; the running-table SQL runs here in DuckDB, in the stack in Spark."""
import json

import duckdb
import pandas as pd
import pytest

from pipelines.streaming import events as ev
from pipelines.streaming import replay
from pipelines.transform import silver

SAMPLE = ev.CONTRACT.parents[2] / "samples" / "zenodo_mini.csv"


@pytest.fixture
def contract():
    return ev.load_contract()


def sample_events():
    return ev.season_events(SAMPLE, "2019-20", "t") + ev.season_events(SAMPLE, "2020-21", "t")


# ---------------------------------------------------------------- CSV row -> event
def test_events_match_silver_ids_scores_and_kickoffs(mini_fact):
    got = pd.DataFrame(sample_events())
    want = mini_fact.assign(kickoff=mini_fact.kickoff_ts.dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                            match_date=mini_fact.match_date.dt.strftime("%Y-%m-%d"))
    cols = ["match_id", "season_id", "match_date", "home_team", "away_team", "home_goals", "away_goals"]
    a = got[cols + ["kickoff_ts"]].sort_values("match_id").reset_index(drop=True)
    b = want[cols + ["kickoff"]].rename(columns={"kickoff": "kickoff_ts"}).sort_values("match_id").reset_index(drop=True)
    b = b.astype({"home_goals": int, "away_goals": int})
    assert len(a) == len(mini_fact) == 24
    pd.testing.assert_frame_equal(a, b, check_dtype=False)


def test_event_carries_provenance_and_no_people():
    e = sample_events()[0]
    assert e["_source_id"] == "DS-01" and e["_run_id"] == "t" and e["_event_ts"] == e["kickoff_ts"]
    assert e["event_id"] == f"{e['match_id']}:full_time"
    assert not {"referee", "Referee", "home_manager", "HomeManager", "attendance"} & set(e)


def test_kickoff_london_to_utc_both_clock_seasons_and_repaired_time():
    assert ev.kickoff_utc(2020, 9, 12, "12:30") == "2020-09-12T11:30:00Z"      # BST
    assert ev.kickoff_utc(2020, 12, 26, "15:00") == "2020-12-26T15:00:00Z"     # GMT
    assert ev.kickoff_utc(2020, 9, 12, "18:30:") == "2020-09-12T17:30:00Z"     # DQ-108 row
    assert ev.kickoff_utc(2020, 9, 12, "") is None


def test_season_code_and_id_are_inverse():
    assert ev.season_code("2020-21") == "2021" and ev.season_id("2021") == "2020-21"
    assert ev.season_id("0001") == "2000-01"
    with pytest.raises(ValueError):
        ev.season_code("2020")


def test_by_date_groups_in_order():
    days = ev.by_date(sample_events())
    assert [d for d, _ in days] == sorted({e["match_date"] for e in sample_events()})
    assert sum(len(g) for _, g in days) == 24


def test_replay_reads_the_newest_landed_file(tmp_path, monkeypatch):
    monkeypatch.setattr(replay, "LANDING", tmp_path)
    with pytest.raises(SystemExit):
        replay.newest_landed()
    for day in ("2026-11-01", "2026-12-01"):
        (tmp_path / f"ingest_date={day}").mkdir()
        (tmp_path / f"ingest_date={day}" / replay.FILE).write_text("x")
    assert replay.newest_landed().parent.name == "ingest_date=2026-12-01"


# ---------------------------------------------------------------- contract
def test_contract_uses_only_keywords_the_validator_knows(contract):
    for rule in contract["properties"].values():
        assert set(rule) <= ev.SUPPORTED
    assert set(contract["required"]) == set(contract["properties"])


def test_every_built_event_keeps_the_contract(contract):
    for e in sample_events():
        assert ev.validate(e, contract) == []
        assert ev.message_error(json.dumps(e).encode(), contract) is None


def test_broken_messages_get_a_reason(contract):
    reasons = [ev.message_error(v, contract) for _, v in ev.bad_messages(4, "t")]
    assert reasons[0].startswith("not JSON")
    assert reasons[1] == "home_goals: -1 < 0"
    assert reasons[2] == "away_goals: missing"
    assert reasons[3] == "home_goals: '0' is not integer"       # strict: a string is not an integer
    assert ev.message_error(None, contract) == "empty value"
    assert "not an object" in ev.message_error(b"[1, 2]", contract)


def test_unknown_field_and_wrong_constant_are_refused(contract):
    e = sample_events()[0]
    assert ev.validate({**e, "referee": "x"}, contract) == ["referee: not in the contract"]
    assert ev.validate({**e, "schema_version": "match_event.v2"}, contract) == ["schema_version: 'match_event.v2' != 'match_event.v1'"]
    assert ev.validate({**e, "kickoff_ts": None}, contract) == []      # no kickoff time in the file: allowed


# ---------------------------------------------------------------- running table
def bronze(rows):
    """Bronze rows as the job writes them (only the columns the SQL reads)."""
    df = pd.DataFrame(rows, columns=["match_id", "season_id", "match_date", "home_team", "away_team", "home_team_id",
                                     "away_team_id", "home_goals", "away_goals", "_ingested_at", "_kafka_offset"])
    df["match_date"] = pd.to_datetime(df.match_date)
    df["_ingested_at"] = pd.to_datetime(df._ingested_at, utc=True)
    return df


def live(df, seasons=("2020-21",)):
    con = duckdb.connect()
    con.register("b", df)
    return con.execute(ev.match_live_sql("b", list(seasons))).df().set_index("team")


def row(mid, home, away, hg, ag, at="2021-01-01", off=0, day="2020-09-12", season="2020-21"):
    return [mid, season, day, home, away, home.lower(), away.lower(), hg, ag, at, off]


def test_running_table_by_hand():
    t = live(bronze([row("m1", "A", "B", 2, 0), row("m2", "C", "A", 1, 1), row("m3", "B", "C", 3, 1, day="2020-09-19")]))
    assert t.loc["A", ["played", "won", "drawn", "lost", "goals_for", "goals_against", "goal_diff", "points"]].tolist() \
        == [2, 1, 1, 0, 3, 1, 2, 4]
    assert t.loc["B", "points"] == 3 and t.loc["C", "points"] == 1
    assert t.sort_values("position").index.tolist() == ["A", "B", "C"]     # 4 pts; B 3 pts GD 0; C 1 pt
    assert str(t.loc["B", "last_match_date"])[:10] == "2020-09-19"


def test_a_match_sent_twice_counts_once_and_the_newest_score_wins():
    once = live(bronze([row("m1", "A", "B", 2, 0)]))
    twice = live(bronze([row("m1", "A", "B", 2, 0, off=0), row("m1", "A", "B", 2, 0, at="2021-01-02", off=7)]))
    pd.testing.assert_frame_equal(once, twice)
    fixed = live(bronze([row("m1", "A", "B", 2, 0, off=0), row("m1", "A", "B", 1, 1, at="2021-01-02", off=7)]))
    assert fixed.loc["A", "points"] == 1 and fixed.loc["A", "played"] == 1


def test_only_the_asked_seasons():
    t = live(bronze([row("m1", "A", "B", 2, 0), row("x1", "A", "B", 0, 5, season="2019-20")]))
    assert set(t.season_id) == {"2020-21"} and t.loc["A", "points"] == 3
    with pytest.raises(ValueError):
        ev.match_live_sql("b", ["2020-21'; DROP TABLE x; --"])


def test_running_table_equals_silver_points_on_samples(mini_fact):
    events = pd.DataFrame(sample_events()).assign(_ingested_at="2021-01-01", _kafka_offset=0)
    b = bronze(events[["match_id", "season_id", "match_date", "home_team", "away_team", "home_team_id", "away_team_id",
                       "home_goals", "away_goals", "_ingested_at", "_kafka_offset"]].values.tolist())
    got = live(b, ["2019-20", "2020-21"]).reset_index().set_index(["season_id", "team"]).sort_index()
    tm = silver.build_team_match(mini_fact)
    want = tm.groupby(["season_id", "team"]).agg(played=("match_id", "size"), points=("points", "sum"),
                                                 goal_diff=("gd", "sum"), goals_for=("goals_for", "sum")).sort_index()
    assert got[["played", "points", "goal_diff", "goals_for"]].astype(int).equals(want.astype(int))


def test_gold_columns_cover_the_sql_output():
    out = live(bronze([row("m1", "A", "B", 2, 0)])).reset_index()
    assert set(out.columns) <= {c for c, _ in ev.GOLD_COLUMNS}
    assert set(ev.GOLD_KEY) <= set(out.columns)
    assert ev.BRONZE_PARTITION in {c for c, _ in ev.BRONZE_COLUMNS}
    assert ev.STREAM_TABLES == ("bronze.match_events", "gold.match_live")


# ---------------------------------------------------------------- Spark checkpoint
def test_checkpoint_offsets_and_lag(tmp_path):
    assert ev.checkpoint_offsets(tmp_path) is None
    (tmp_path / "offsets").mkdir()
    (tmp_path / "commits").mkdir()
    for i, offs in ((0, {"0": 10, "1": 4}), (1, {"0": 12, "1": 9, "2": 3})):
        (tmp_path / "offsets" / str(i)).write_text(
            "v1\n" + json.dumps({"batchWatermarkMs": 0}) + "\n" + json.dumps({ev.TOPIC: offs}) + "\n")
    (tmp_path / "offsets" / ".1.crc").write_text("x")
    (tmp_path / "commits" / "0").write_text("v1\n{}\n")
    assert ev.checkpoint_offsets(tmp_path) == (1, {0: 12, 1: 9, 2: 3})                     # newest planned
    assert ev.checkpoint_offsets(tmp_path, committed=True) == (0, {0: 10, 1: 4})          # newest finished
    assert ev.checkpoint_offsets(tmp_path, 7) is None
    assert ev.lag({0: 12, 1: 9, 2: 5}, {0: 12, 1: 9, 2: 3}) == 2
    assert ev.lag({0: 12, 1: 9}, {0: 10, 1: 4}) == 7
    assert ev.lag({0: 3}, {}) == 3
