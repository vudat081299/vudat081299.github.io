"""BQ-3 Python/DuckDB asset: chronological resetting CUSUM on team goal diff & shot conversion."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

import duckdb
import pyarrow as pa

from pipelines.common.iceberg import table_exists

BQ3_SCHEMA = pa.schema([
    pa.field("team_id", pa.string(), nullable=False),
    pa.field("team_name_canonical", pa.string(), nullable=False),
    pa.field("season_id", pa.string(), nullable=False),
    pa.field("match_id", pa.string(), nullable=False),
    pa.field("match_date", pa.date32(), nullable=False),
    pa.field("team_match_seq", pa.int64(), nullable=False),
    pa.field("manager_id", pa.string(), nullable=True),
    pa.field("manager_name_canonical", pa.string(), nullable=True),
    pa.field("tenure_id", pa.string(), nullable=True),
    pa.field("tenure_start_date", pa.date32(), nullable=True),
    pa.field("tenure_start_source", pa.string(), nullable=False),
    pa.field("start_ds08_revision_id", pa.string(), nullable=True),
    pa.field("is_caretaker", pa.bool_(), nullable=False),
    pa.field("is_manager_change", pa.bool_(), nullable=False),
    pa.field("goal_diff", pa.int64(), nullable=False),
    pa.field("rolling_5_gd", pa.float64(), nullable=False),
    pa.field("shot_conversion", pa.float64(), nullable=True),
    pa.field("rolling_5_shot_conv", pa.float64(), nullable=True),
    pa.field("cusum_pos_gd", pa.float64(), nullable=False),
    pa.field("cusum_neg_gd", pa.float64(), nullable=False),
    pa.field("cusum_pos_conv", pa.float64(), nullable=False),
    pa.field("cusum_neg_conv", pa.float64(), nullable=False),
    pa.field("threshold_h", pa.float64(), nullable=False),
    pa.field("is_break_up", pa.bool_(), nullable=False),
    pa.field("is_break_down", pa.bool_(), nullable=False),
    pa.field("break_near_manager_change", pa.bool_(), nullable=False),
])


def compute_cusum_rows(
    rows: list[dict[str, Any]],
    *,
    mu_gd: float = 0.0,
    k_gd: float = 0.5,
    h_gd: float = 5.0,
    mu_conv: float = 0.10,
    k_conv: float = 0.05,
    near_days: int = 35,
) -> list[dict[str, Any]]:
    """Compute strictly chronological resetting CUSUM per team_id (zero future-leakage)."""
    by_team: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by_team.setdefault(r["team_id"], []).append(r)

    out: list[dict[str, Any]] = []
    for team_id in sorted(by_team):
        team_rows = sorted(
            by_team[team_id],
            key=lambda x: (x["match_date"], x.get("kickoff_ts") or "", x["match_id"]),
        )
        gd_window: list[float] = []
        conv_window: list[float] = []
        c_pos_gd = 0.0
        c_neg_gd = 0.0
        c_pos_conv = 0.0
        c_neg_conv = 0.0

        for r in team_rows:
            gd = float(r["goal_diff"])
            gd_window.append(gd)
            if len(gd_window) > 5:
                gd_window.pop(0)
            rolling_5_gd = sum(gd_window) / len(gd_window)

            conv = r["shot_conversion"]
            if conv is not None:
                conv_f = float(conv)
                conv_window.append(conv_f)
                if len(conv_window) > 5:
                    conv_window.pop(0)
                c_pos_conv = max(0.0, c_pos_conv + (conv_f - mu_conv) - k_conv)
                c_neg_conv = max(0.0, c_neg_conv - (conv_f - mu_conv) - k_conv)
            rolling_5_conv = (sum(conv_window) / len(conv_window)) if conv_window else None

            c_pos_gd = max(0.0, c_pos_gd + (gd - mu_gd) - k_gd)
            c_neg_gd = max(0.0, c_neg_gd - (gd - mu_gd) - k_gd)

            is_break_up = c_pos_gd >= h_gd
            is_break_down = c_neg_gd >= h_gd
            is_mgr_change = bool(r["is_manager_change"])
            t_start = r.get("tenure_start_date")
            near_mgr = False
            if is_break_up or is_break_down:
                if is_mgr_change:
                    near_mgr = True
                elif t_start is not None and r["match_date"] is not None:
                    near_mgr = abs(r["match_date"] - t_start) <= timedelta(days=near_days)

            out.append({
                "team_id": team_id,
                "team_name_canonical": r["team_name_canonical"],
                "season_id": r["season_id"],
                "match_id": r["match_id"],
                "match_date": r["match_date"],
                "team_match_seq": int(r["team_match_seq"]),
                "manager_id": r.get("manager_id"),
                "manager_name_canonical": r.get("manager_name_canonical"),
                "tenure_id": r.get("tenure_id"),
                "tenure_start_date": t_start,
                "tenure_start_source": r["tenure_start_source"],
                "start_ds08_revision_id": r.get("start_ds08_revision_id"),
                "is_caretaker": bool(r["is_caretaker"]),
                "is_manager_change": is_mgr_change,
                "goal_diff": int(r["goal_diff"]),
                "rolling_5_gd": round(rolling_5_gd, 4),
                "shot_conversion": round(float(conv), 4) if conv is not None else None,
                "rolling_5_shot_conv": round(rolling_5_conv, 4) if rolling_5_conv is not None else None,
                "cusum_pos_gd": round(c_pos_gd, 4),
                "cusum_neg_gd": round(c_neg_gd, 4),
                "cusum_pos_conv": round(c_pos_conv, 4),
                "cusum_neg_conv": round(c_neg_conv, 4),
                "threshold_h": h_gd,
                "is_break_up": is_break_up,
                "is_break_down": is_break_down,
                "break_near_manager_change": near_mgr,
            })

            # Reset CUSUM accumulator after a break is detected so subsequent matches detect new shifts
            if is_break_up:
                c_pos_gd = 0.0
            if is_break_down:
                c_neg_gd = 0.0
    return out


def build_bq3_team_cusum_staging(con: duckdb.DuckDBPyConnection, *, alias: str | None = "lake") -> int:
    """Read silver.fact_team_match + dims, compute CUSUM, and write gold_staging.bq3_team_cusum."""
    prefix = f"{alias}." if alias else ""
    sql = f"""
    SELECT
        ftm.team_id,
        dt.team_name_canonical,
        ftm.season_id,
        ftm.match_id,
        ftm.match_date,
        ftm.kickoff_ts,
        ftm.team_match_seq,
        ftm.manager_id,
        dm.manager_name_canonical,
        ftm.tenure_id,
        -- DS-08 appointment (or vacancy for an unlisted caretaker); NULL for spell_start (REQ-05)
        dmt.tenure_start_date,
        dmt.start_source AS tenure_start_source,
        dmt.start_ds08_revision_id,
        ftm.is_caretaker,
        ftm.is_manager_change,
        ftm.goal_diff,
        ftm.shot_conversion
    FROM {prefix}silver.fact_team_match ftm
    JOIN {prefix}silver.dim_team dt ON ftm.team_id = dt.team_id
    LEFT JOIN {prefix}silver.dim_manager dm ON ftm.manager_id = dm.manager_id
    LEFT JOIN {prefix}silver.dim_manager_tenure dmt ON ftm.tenure_id = dmt.tenure_id
    ORDER BY ftm.team_id, ftm.match_date, ftm.kickoff_ts, ftm.match_id
    """
    cur = con.execute(sql)
    cols = [d[0] for d in cur.description]
    raw_rows = [dict(zip(cols, row)) for row in cur.fetchall()]
    computed = compute_cusum_rows(raw_rows)
    arrow_tbl = pa.Table.from_pylist(computed, schema=BQ3_SCHEMA)

    fqn = f"{prefix}gold_staging.bq3_team_cusum"
    con.register("_bq3_incoming", arrow_tbl)
    try:
        if alias:
            con.execute(f"DROP TABLE IF EXISTS {fqn}")
            con.execute(f"CREATE TABLE {fqn} AS SELECT * FROM _bq3_incoming")
        else:
            con.execute(f"CREATE SCHEMA IF NOT EXISTS gold_staging")
            con.execute(f"CREATE OR REPLACE TABLE {fqn} AS SELECT * FROM _bq3_incoming")
    finally:
        con.unregister("_bq3_incoming")

    catalog = alias or con.execute("SELECT current_database()").fetchone()[0]
    if table_exists(con, "gold_staging", "dataset_meta", alias=catalog):
        meta_fqn = f"{prefix}gold_staging.dataset_meta"
        con.execute(f"DELETE FROM {meta_fqn} WHERE table_name = 'gold.bq3_team_cusum'")
        con.execute(
            f"""
            INSERT INTO {meta_fqn}
            SELECT
                'gold.bq3_team_cusum' AS table_name,
                CURRENT_TIMESTAMP AS last_updated_ts,
                {arrow_tbl.num_rows} AS row_count,
                seasons_covered,
                xg_non_null_pct,
                active_caveats
            FROM {meta_fqn}
            LIMIT 1
            """
        )
    return arrow_tbl.num_rows
