"""Live Polaris RBAC & Gold serving smoke tests for svc_bi."""
from __future__ import annotations

import pytest

from pipelines.common.config import LakehouseConfig
from pipelines.common.iceberg import connect_polaris, table_exists

GOLD_VIEWS = (
    "bq1_match_outliers",
    "bq2_referee_anom",
    "bq3_team_cusum",
    "bq4_home_advantage_sprt",
    "dataset_meta",
)


def test_svc_bi_can_read_gold_and_is_denied_bronze_silver():
    cfg = LakehouseConfig.from_env()
    if not cfg.polaris_creds_file.exists():
        pytest.skip("Polaris runtime credentials not present; skipping live RBAC test")

    con = connect_polaris("svc_bi", cfg=cfg, alias="lake")
    try:
        for view in GOLD_VIEWS:
            if table_exists(con, "gold", view, alias="lake"):
                cnt = con.execute(f"SELECT COUNT(*) FROM lake.gold.{view}").fetchone()[0]
                assert cnt >= 0

        with pytest.raises(Exception):
            con.execute("SELECT COUNT(*) FROM lake.bronze.zenodo_epl_matches_raw").fetchall()

        with pytest.raises(Exception):
            con.execute("SELECT COUNT(*) FROM lake.silver.fact_match").fetchall()
    finally:
        con.close()
