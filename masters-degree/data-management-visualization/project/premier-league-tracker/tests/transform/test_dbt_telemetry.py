"""Offline tests for REQ-16/REQ-17 telemetry: dbt run_results.json + manifest.json -> ops.dq_results / ops.pipeline_runs."""
from __future__ import annotations

import json
from pathlib import Path

import duckdb

from pipelines.common.telemetry import dbt_model_results, dbt_test_checks, dq_id, record_stage_failure
from pipelines.transform.run_dbt import record_dbt_run_telemetry, record_dbt_test_telemetry

CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"
DB = "epl"  # catalog name of a DuckDB file epl.duckdb, as dbt's local_test target names relations


def _model(name: str, schema: str, materialized: str = "iceberg_table") -> dict:
    return {
        "resource_type": "model",
        "name": name,
        "alias": name,
        "schema": schema,
        "database": DB,
        "relation_name": f'"{DB}"."{schema}"."{name}"',
        "config": {"materialized": materialized},
        "depends_on": {"nodes": []},
    }


def _test(name: str, models: list[str], severity: str = "ERROR", dq_id=None, attached: str | None = None) -> dict:
    meta = {"dq_id": dq_id} if dq_id else {}
    return {
        "resource_type": "test",
        "name": name,
        "config": {"severity": severity, "meta": meta},
        "depends_on": {"nodes": models},
        "attached_node": attached,
    }


def _manifest() -> dict:
    nodes = {
        "model.p.stg_matches": _model("stg_matches", "staging", materialized="view"),
        "model.p.fact_match": _model("fact_match", "silver"),
        "model.p.fact_team_match": _model("fact_team_match", "silver"),
        "test.p.unique_fact_match_match_id": _test(
            "unique_fact_match_match_id", ["model.p.fact_match"], dq_id="DQ-001", attached="model.p.fact_match"
        ),
        "test.p.not_null_a": _test("not_null_fact_match_a", ["model.p.fact_match"], dq_id="DQ-002", attached="model.p.fact_match"),
        "test.p.not_null_b": _test("not_null_fact_match_b", ["model.p.fact_match"], dq_id="DQ-002", attached="model.p.fact_match"),
        "test.p.xg": _test("test_xg_asymmetric_nulls", ["model.p.fact_match"], severity="warn", dq_id="DQ-006"),
        "test.p.volume": _test("test_volume", ["model.p.fact_match", "model.p.fact_team_match"], dq_id="DQ-008"),
        "test.p.no_id": _test("not_null_fact_team_match_team_id", ["model.p.fact_team_match"], attached="model.p.fact_team_match"),
        "test.p.skipped": _test("test_skipped", ["model.p.fact_match"], dq_id="DQ-005"),
    }
    return {"nodes": nodes}


def _timing() -> list[dict]:
    return [
        {"name": "compile", "started_at": "2026-12-06T10:00:00.123456Z", "completed_at": "2026-12-06T10:00:01.0Z"},
        {"name": "execute", "started_at": "2026-12-06T10:00:01.0Z", "completed_at": "2026-12-06T10:00:03.987654Z"},
    ]


def _run_results_build() -> dict:
    return {"results": [
        {"unique_id": "model.p.stg_matches", "status": "success", "timing": _timing(), "execution_time": 0.1},
        {"unique_id": "model.p.fact_match", "status": "success", "timing": _timing(), "execution_time": 2.9},
        {"unique_id": "model.p.fact_team_match", "status": "error", "timing": _timing(), "execution_time": 0.2,
         "message": "Binder Error: column x not found"},
    ]}


def _run_results_test() -> dict:
    res = [
        ("test.p.unique_fact_match_match_id", "pass", 0),
        ("test.p.not_null_a", "pass", 0),
        ("test.p.not_null_b", "fail", 2),
        ("test.p.xg", "warn", 1),
        ("test.p.volume", "pass", 0),
        ("test.p.no_id", "error", None),
        ("test.p.skipped", "skipped", None),
    ]
    return {"results": [{"unique_id": u, "status": s, "failures": f, "message": None if s == "pass" else s} for u, s, f in res]}


def test_dq_id_from_meta():
    assert dq_id({"name": "x", "config": {"meta": {"dq_id": "DQ-013"}}}) == "DQ-013"
    assert dq_id({"name": "test_dq009_grain", "config": {}}) is None


def test_dbt_test_checks_aggregate_per_dq_id():
    checks = {c["check_id"]: c for c in dbt_test_checks(_run_results_test(), _manifest(), {"DQ-008": "silver.fact_team_match"})}
    assert set(checks) == {"DQ-001", "DQ-002", "DQ-006", "DQ-008", "not_null_fact_team_match_team_id"}
    assert checks["DQ-002"]["status"] == "fail" and checks["DQ-002"]["rows_failed"] == 2
    assert checks["DQ-002"]["severity"] == "error"  # schema.yml tests report ERROR
    assert checks["DQ-006"] == {**checks["DQ-006"], "status": "warn", "severity": "warn", "rows_failed": 1, "dataset": "silver.fact_match"}
    assert checks["DQ-008"]["dataset"] == "silver.fact_team_match"  # model from the dq-rules dataset
    assert checks["DQ-008"]["relation"] == '"epl"."silver"."fact_team_match"'
    no_id = checks["not_null_fact_team_match_team_id"]
    assert no_id["status"] == "fail" and no_id["rows_failed"] is None  # dbt runtime error
    assert "error" in no_id["detail"]


def test_dbt_model_results_tables_only():
    res = {m["dataset"]: m for m in dbt_model_results(_run_results_build(), _manifest())}
    assert set(res) == {"silver.fact_match", "silver.fact_team_match"}
    fm = res["silver.fact_match"]
    assert (fm["started_at"], fm["ended_at"], fm["duration_s"]) == ("2026-12-06T10:00:00Z", "2026-12-06T10:00:03Z", 2.9)
    assert res["silver.fact_team_match"]["status"] == "error"


def _write_artifacts(dbt_dir: Path, run_results: dict) -> None:
    (dbt_dir / "target").mkdir(parents=True, exist_ok=True)
    (dbt_dir / "target" / "manifest.json").write_text(json.dumps(_manifest()), encoding="utf-8")
    (dbt_dir / "target" / "run_results.json").write_text(json.dumps(run_results), encoding="utf-8")


def _local_lake(tmp_path: Path) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(str(tmp_path / f"{DB}.duckdb"))
    for schema in ("bronze", "silver", "ops"):
        con.execute(f"CREATE SCHEMA {schema}")
    con.execute("CREATE TABLE bronze.zenodo_epl_matches_raw AS SELECT * FROM range(4) t(i)")
    con.execute("CREATE TABLE silver.fact_match AS SELECT * FROM range(3) t(i)")
    return con


def test_record_dbt_run_telemetry_rows_and_failed_model(tmp_path: Path):
    con = _local_lake(tmp_path)
    _write_artifacts(tmp_path / "dbt", _run_results_build())
    failed = record_dbt_run_telemetry(con, run_id="r1", dbt_dir=tmp_path / "dbt", alias=DB)
    assert failed == 1
    rows = con.execute(
        "SELECT dataset, layer, source_id, status, records_in, records_out, records_rejected, error_message"
        " FROM ops.pipeline_runs ORDER BY dataset"
    ).fetchall()
    assert rows == [
        ("silver.fact_match", "silver", "DS-01,DS-02,DS-08", "success", 4, 3, 0, None),  # records_in = Bronze rows
        ("silver.fact_team_match", "silver", "DS-01,DS-02,DS-08", "failed", 0, 0, 0, "Binder Error: column x not found"),
    ]


def test_record_dbt_test_telemetry_writes_rows_checked(tmp_path: Path):
    con = _local_lake(tmp_path)
    _write_artifacts(tmp_path / "dbt", _run_results_test())
    record_dbt_test_telemetry(con, run_id="r1", dbt_dir=tmp_path / "dbt", contracts_dir=CONTRACTS, alias=DB)
    got = {r[0]: r[1:] for r in con.execute(
        "SELECT check_id, dataset, severity, status, rows_checked, rows_failed FROM ops.dq_results"
    ).fetchall()}
    assert got["DQ-006"] == ("silver.fact_match", "warn", "warn", 3, 1)
    assert got["DQ-002"] == ("silver.fact_match", "error", "fail", 3, 2)
    assert got["not_null_fact_team_match_team_id"] == ("silver.fact_team_match", "error", "fail", None, None)  # table missing


def test_record_stage_failure(tmp_path: Path):
    con = _local_lake(tmp_path)
    record_stage_failure(
        con, run_id="r1", job="bq3_cusum", source_id="DS-01,DS-08", layer="gold_staging",
        dataset="gold_staging.bq3_team_cusum", started_at="2026-12-06T10:00:00Z", error_message="boom", alias=DB,
    )
    assert con.execute("SELECT status, error_message, records_out FROM ops.pipeline_runs").fetchall() == [("failed", "boom", 0)]
