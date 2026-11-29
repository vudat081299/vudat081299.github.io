"""up-lite store: write-audit-publish on local Parquet, and the Dagster graph built from the registry."""
import pandas as pd
import pytest

from orchestration.lakehouse import LocalStore
from pipelines.analytics import BQS


def test_promote_copies_staging_to_gold_and_keeps_old_gold_until_then():
    s = LocalStore()
    s.write("gold_staging", "bq9_demo", pd.DataFrame({"x": [1, 2]}))
    s.promote(["bq9_demo"])
    s.write("gold_staging", "bq9_demo", pd.DataFrame({"x": [1, 2, 3]}))
    assert len(s.read("gold", "bq9_demo")) == 2          # staging changed, gold not yet
    s.promote(["bq9_demo"])
    assert len(s.read("gold", "bq9_demo")) == 3


def test_append_keeps_earlier_rows():
    s = LocalStore()
    s.write("ops", "pipeline_runs", pd.DataFrame({"run_id": ["a"]}), mode="append")
    s.write("ops", "pipeline_runs", pd.DataFrame({"run_id": ["b"]}), mode="append")
    assert s.read("ops", "pipeline_runs").run_id.tolist() == ["a", "b"]


def test_dagster_graph_has_one_asset_per_bq():
    pytest.importorskip("dagster")
    from orchestration.definitions import defs
    keys = {k.to_user_string() for k in defs.resolve_asset_graph().get_all_asset_keys()}
    assert {f"gold_{bq.id}" for bq in BQS} <= keys
    assert {"bronze_zenodo_matches", "silver_matches", "dq_gate", "gold_audit", "promote_gold"} <= keys
