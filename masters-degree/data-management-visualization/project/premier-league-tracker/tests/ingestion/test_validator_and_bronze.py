"""Unit and live-stack integration tests for Bronze ingestion, schemas, quarantine, and RBAC."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

from pipelines.common.config import LakehouseConfig
from pipelines.common.iceberg import connect_polaris, s3_client
from pipelines.ingestion import (
    ingest_espn,
    ingest_football_data,
    ingest_fpl_api,
    ingest_statsbomb,
    ingest_vaastav,
    ingest_zenodo,
)
from pipelines.ingestion.base import read_csv_rows
from pipelines.ingestion.validator import SchemaValidator, write_quarantine

SAMPLES_DIR = Path("/app/samples")
SCHEMAS_DIR = Path("/app/contracts/schemas")
FIXED_TS = "2026-12-02T10:00:00Z"
FIXED_RUN = "pytest_unit_run"


# ---------------------------------------------------------------------------
# 1. Golden sample validation across all 8 Phase 1 schemas + Phase 2 stream
# ---------------------------------------------------------------------------

def test_ds01_zenodo_sample_validates_and_builds_arrow():
    headers, rows = read_csv_rows(SAMPLES_DIR / "zenodo_sample.csv")
    records = [
        ingest_zenodo.parse_zenodo_row(raw, row_num, ingested_at=FIXED_TS, run_id=FIXED_RUN)
        for row_num, raw in rows
    ]
    res = SchemaValidator(SCHEMAS_DIR / "zenodo_epl_matches.schema.json").validate_batch(records)
    assert len(res.valid_records) == 25
    assert len(res.rejected_records) == 0
    assert any(r["Time"] == "18:30:" for r in res.valid_records)  # DQI-005 preserved raw
    tbl = ingest_zenodo.build_zenodo_arrow(headers, res.valid_records)
    assert tbl.num_rows == 25
    assert tbl.num_columns == len(headers) + 5


def test_ds02_football_data_evolving_samples_validate_with_drift():
    records = []
    for code in ("0001", "2425"):
        _, rows = read_csv_rows(SAMPLES_DIR / f"football_data_{code}_sample.csv")
        for row_num, raw in rows:
            records.append(
                ingest_football_data.parse_football_data_row(
                    raw, row_num, season_code=code, ingested_at=FIXED_TS, run_id=FIXED_RUN
                )
            )
    res = SchemaValidator(SCHEMAS_DIR / "football_data_odds.schema.json").validate_batch(records)
    assert len(res.valid_records) == 20
    assert len(res.rejected_records) == 0
    assert len(res.drift_fields) > 20  # evolving bookmaker cols across 2000-01 vs 2024-25
    tbl = ingest_football_data.build_football_data_arrow(res.valid_records)
    assert tbl.num_rows == 20
    assert all(v is not None for v in tbl["extra_json"].to_pylist())


def test_ds03_vaastav_evolving_samples_validate():
    records = []
    for season in ("2016-17", "2024-25"):
        _, rows = read_csv_rows(SAMPLES_DIR / f"vaastav_{season}_sample.csv")
        for row_num, raw in rows:
            records.append(
                ingest_vaastav.parse_vaastav_row(
                    raw, row_num, season_id=season, ingested_at=FIXED_TS, run_id=FIXED_RUN
                )
            )
    res = SchemaValidator(SCHEMAS_DIR / "vaastav_fpl_gw.schema.json").validate_batch(records)
    assert len(res.valid_records) == 30
    assert len(res.rejected_records) == 0
    assert len(res.drift_fields) > 0
    tbl = ingest_vaastav.build_vaastav_arrow(res.valid_records)
    assert tbl.num_rows == 30


def test_ds04_fpl_api_samples_validate():
    boot = json.loads((SAMPLES_DIR / "fpl_bootstrap_sample.json").read_text(encoding="utf-8"))
    boot_recs = [
        ingest_fpl_api._attach_provenance(el, ingested_at=FIXED_TS, run_id=FIXED_RUN)
        for el in boot["elements"]
    ]
    b_res = SchemaValidator(SCHEMAS_DIR / "fpl_bootstrap_player.schema.json").validate_batch(boot_recs)
    assert len(b_res.valid_records) == 15
    assert len(b_res.rejected_records) == 0
    assert ingest_fpl_api.build_bootstrap_arrow(b_res.valid_records, ingest_date="2026-12-02").num_rows == 15

    fixtures = json.loads((SAMPLES_DIR / "fpl_fixtures_sample.json").read_text(encoding="utf-8"))
    fix_recs = [
        ingest_fpl_api._attach_provenance(fx, ingested_at=FIXED_TS, run_id=FIXED_RUN)
        for fx in fixtures
    ]
    f_res = SchemaValidator(SCHEMAS_DIR / "fpl_fixture.schema.json").validate_batch(fix_recs)
    assert len(f_res.valid_records) == 15
    assert len(f_res.rejected_records) == 0
    assert ingest_fpl_api.build_fixtures_arrow(f_res.valid_records, ingest_date="2026-12-02").num_rows == 15


def test_ds05_statsbomb_sample_validates():
    matches = json.loads((SAMPLES_DIR / "statsbomb_sample.json").read_text(encoding="utf-8"))
    recs = []
    for m in matches:
        r = dict(m)
        r.update({
            "_source_id": "DS-05",
            "_ingested_at": FIXED_TS,
            "_run_id": FIXED_RUN,
            "_schema_version": "0.1.0",
        })
        recs.append(r)
    res = SchemaValidator(SCHEMAS_DIR / "statsbomb_match.schema.json").validate_batch(recs)
    assert len(res.valid_records) == 10
    assert len(res.rejected_records) == 0
    assert ingest_statsbomb.build_statsbomb_arrow(res.valid_records).num_rows == 10


def test_ds06_espn_samples_validate():
    teams_payload = json.loads((SAMPLES_DIR / "espn_teams_sample.json").read_text(encoding="utf-8"))
    team_recs = [
        ingest_espn._attach_provenance(t, ingested_at=FIXED_TS, run_id=FIXED_RUN)
        for t in ingest_espn._extract_espn_teams(teams_payload)
    ]
    t_res = SchemaValidator(SCHEMAS_DIR / "espn_team.schema.json").validate_batch(team_recs)
    assert len(t_res.valid_records) == 5
    assert len(t_res.rejected_records) == 0
    assert ingest_espn.build_teams_arrow(t_res.valid_records, ingest_date="2026-12-02").num_rows == 5

    sb_payload = json.loads((SAMPLES_DIR / "espn_scoreboard_sample.json").read_text(encoding="utf-8"))
    sb_recs = [
        ingest_espn._attach_provenance(ev, ingested_at=FIXED_TS, run_id=FIXED_RUN)
        for ev in sb_payload["events"]
    ]
    sb_res = SchemaValidator(SCHEMAS_DIR / "espn_scoreboard_event.schema.json").validate_batch(sb_recs)
    assert len(sb_res.valid_records) == len(sb_recs)
    assert len(sb_res.rejected_records) == 0
    assert ingest_espn.build_scoreboard_arrow(sb_res.valid_records, ingest_date="2026-12-02").num_rows == len(sb_recs)


def test_ds07_phase2_stream_schema_accepts_valid_and_rejects_malformed():
    validator = SchemaValidator(SCHEMAS_DIR / "match_event_stream.schema.json")
    valid_event = {
        "event_id": "evt_001",
        "match_id": "2025-26_ARS_MCI",
        "season_id": "2025-26",
        "event_type": "goal",
        "match_minute": 42,
        "stoppage_minute": None,
        "team_id": "ARS",
        "home_score": 1,
        "away_score": 0,
        "xg_value": 0.34,
        "_event_ts": "2026-02-01T15:42:00Z",
        "_source_id": "DS-07",
        "_ingested_at": FIXED_TS,
        "_run_id": FIXED_RUN,
        "_schema_version": "0.1.0",
    }
    bad_event = dict(valid_event, event_type="corner_kick", _event_ts="not-a-timestamp")
    res = validator.validate_batch([valid_event, bad_event])
    assert len(res.valid_records) == 1
    assert len(res.rejected_records) == 1
    assert "event_type" in res.rejected_records[0]["error_reason"]


def test_malformed_zenodo_record_quarantined_to_minio():
    _, rows = read_csv_rows(SAMPLES_DIR / "zenodo_sample.csv")
    good = ingest_zenodo.parse_zenodo_row(rows[0][1], 1, ingested_at=FIXED_TS, run_id=FIXED_RUN)
    bad = dict(good, Result="INVALID", HomeGoal=-3, _source_row_num=999999)
    res = SchemaValidator(SCHEMAS_DIR / "zenodo_epl_matches.schema.json").validate_batch([good, bad])
    assert len(res.valid_records) == 1
    assert len(res.rejected_records) == 1
    assert "Result" in res.rejected_records[0]["error_reason"] or "HomeGoal" in res.rejected_records[0]["error_reason"]

    cfg = LakehouseConfig.from_env()
    uri = write_quarantine(
        source_id="_pytest",
        dataset="zenodo_epl_matches_raw",
        run_id="pytest_smoke",
        rejected_records=res.rejected_records,
        cfg=cfg,
    )
    assert uri is not None and uri.startswith(f"s3://{cfg.minio_bucket}/quarantine/_pytest/")
    key = uri.split(f"s3://{cfg.minio_bucket}/", 1)[1]
    obj = s3_client("svc_ingest", cfg).get_object(Bucket=cfg.minio_bucket, Key=key)
    payload = [json.loads(line) for line in obj["Body"].read().decode("utf-8").splitlines() if line]
    assert len(payload) == 1
    assert payload[0]["row_index"] == 999999


# ---------------------------------------------------------------------------
# 2. Live Polaris Bronze & RBAC / Immutability verification
# ---------------------------------------------------------------------------

def test_live_polaris_bronze_row_counts_and_telemetry():
    cfg = LakehouseConfig.from_env()
    con = connect_polaris("svc_ingest", cfg)
    try:
        assert con.execute("SELECT COUNT(*) FROM lake.bronze.zenodo_epl_matches_raw").fetchone()[0] == 9880
        assert con.execute("SELECT COUNT(DISTINCT Season) FROM lake.bronze.zenodo_epl_matches_raw").fetchone()[0] == 26
        assert con.execute("SELECT COUNT(*) FROM lake.bronze.zenodo_epl_matches_raw WHERE _source_id IS NULL").fetchone()[0] == 0
        assert con.execute("SELECT COUNT(*) FROM lake.bronze.football_data_odds_raw").fetchone()[0] == 9880
        assert con.execute("SELECT COUNT(*) FROM lake.bronze.vaastav_fpl_gw_raw").fetchone()[0] >= 250000
        assert con.execute("SELECT COUNT(*) FROM lake.bronze.fpl_bootstrap_raw").fetchone()[0] >= 500
        assert con.execute("SELECT COUNT(*) FROM lake.bronze.fpl_fixtures_raw").fetchone()[0] == 380
        assert con.execute("SELECT COUNT(*) FROM lake.bronze.statsbomb_matches_raw").fetchone()[0] == 418
        assert con.execute("SELECT COUNT(*) FROM lake.bronze.espn_teams_raw").fetchone()[0] == 20
        assert con.execute("SELECT COUNT(*) FROM lake.ops.pipeline_runs").fetchone()[0] >= 8
        assert con.execute("SELECT COUNT(*) FROM lake.ops.dq_results").fetchone()[0] >= 8
    finally:
        con.close()


def test_rbac_and_bronze_immutability():
    cfg = LakehouseConfig.from_env()

    # svc_ingest cannot write to gold
    con_ing = connect_polaris("svc_ingest", cfg)
    try:
        with pytest.raises(Exception):
            con_ing.execute("CREATE TABLE lake.gold._rbac_forbidden_test (id INT)")
    finally:
        con_ing.close()

    # svc_bi cannot read bronze
    con_bi = connect_polaris("svc_bi", cfg)
    try:
        with pytest.raises(Exception):
            con_bi.execute("SELECT COUNT(*) FROM lake.bronze.zenodo_epl_matches_raw").fetchall()
    finally:
        con_bi.close()

    # svc_ingest S3 policy denies DeleteObject on warehouse/bronze/*
    s3 = s3_client("svc_ingest", cfg)
    objs = s3.list_objects_v2(Bucket=cfg.minio_bucket, Prefix="warehouse/bronze/", MaxKeys=1).get("Contents", [])
    assert objs, "Expected Iceberg files under warehouse/bronze/"
    with pytest.raises(ClientError) as exc_info:
        s3.delete_object(Bucket=cfg.minio_bucket, Key=objs[0]["Key"])
    assert exc_info.value.response["Error"]["Code"] == "AccessDenied"
