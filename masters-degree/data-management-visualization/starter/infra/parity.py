"""`make parity`: every gold.* table of the lakehouse equals what run_local computes from the same raw files.

    docker compose -f infra/docker-compose.yml run --rm tools python infra/parity.py      # after run_local

Lakehouse side: each table of the Iceberg namespace gold, read through Polaris as svc_bi (read-only), without the
_row_order column. Local side: data/gold/<table>.parquet written by `python -m pipelines.run_local` (`make parity`
runs it first, --offline, on the CSV and Wikipedia cache that `make run` left in data/). The four SQL halves of
the BQs (gold.bq1_match_totals, bq2_referee_cards, bq3_team_signal, bq4_season_results) are dbt models with no
Parquet file in run_local: their local side is the Python they replace, applied to data/silver (the same functions
tests/infra/test_dbt_parity.py checks on samples/).
Compared: column names, row count, then the rows sorted on every column; floats within rtol 1e-9, timestamps
in UTC, NULL = NULL. Exit 1 if any table differs or exists on one side only.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, "/opt/starter")
from orchestration.lakehouse import ROW_COL, connect  # noqa: E402
from pipelines.common import paths  # noqa: E402
from pipelines.streaming.events import STREAM_TABLES  # noqa: E402

RTOL, ATOL = 1e-9, 1e-12


def sql_halves(silver: Path) -> dict[str, pd.DataFrame]:
    """run_local's equivalent of each dbt model in dbt/models/gold_staging/bq*.sql."""
    from pipelines.analytics import anom, outliers, sprt
    from pipelines.transform import quality
    fact = pd.read_parquet(silver / "fact_match.parquet")
    tm = pd.read_parquet(silver / "fact_team_match.parquet")
    usable = quality.xg_usable_seasons(quality.xg_season_check(fact))
    totals = outliers.match_totals(fact)
    totals["xg"] = totals.xg.where(totals.season_id.isin(usable))       # DQ-301: quarantined xG is NULL in SQL
    totals["xg_usable"] = totals.season_id.isin(usable)                 # the dbt model states it per row
    signal = tm[["season_id", "team", "team_id", "team_match_no", "match_id", "match_date", "is_home", "gd"]].assign(
        xgd=tm.xgd.where(tm.season_id.isin(usable)), xg_usable=tm.season_id.isin(usable), points=tm.points)
    return {"bq1_match_totals": totals, "bq2_referee_cards": anom.card_table(fact),
            "bq3_team_signal": signal, "bq4_season_results": sprt.home_table(fact)}


def canon(col: pd.Series) -> tuple[str, pd.Series]:
    """(kind, values) on a common footing: 'num' float64, 'time' UTC ns, 'text' str or None."""
    s = col.reset_index(drop=True)
    if isinstance(s.dtype, pd.DatetimeTZDtype) or pd.api.types.is_datetime64_any_dtype(s):
        return "time", pd.to_datetime(s, utc=True).dt.tz_localize(None).astype("datetime64[ns]")
    if pd.api.types.is_bool_dtype(s) or pd.api.types.is_numeric_dtype(s):
        return "num", pd.to_numeric(s.astype("object").where(s.notna(), None), errors="raise").astype("float64")
    if s.map(lambda v: hasattr(v, "isoformat")).any():                 # date objects
        return "time", pd.to_datetime(s, utc=True).dt.tz_localize(None).astype("datetime64[ns]")
    return "text", s.map(lambda v: None if v is None or (isinstance(v, float) and np.isnan(v)) else
                         str(list(v)) if isinstance(v, (list, tuple, np.ndarray)) else str(v))


def compare(name: str, lake: pd.DataFrame, local: pd.DataFrame) -> tuple[bool, str]:
    lake = lake.drop(columns=[ROW_COL], errors="ignore")
    if set(lake.columns) != set(local.columns):
        return False, (f"columns differ: only lake {sorted(set(lake.columns) - set(local.columns))}, "
                       f"only local {sorted(set(local.columns) - set(lake.columns))}")
    if len(lake) != len(local):
        return False, f"rows: lake {len(lake)}, local {len(local)}"
    cols = list(local.columns)
    a, b, kinds = {}, {}, {}
    for c in cols:
        ka, va = canon(lake[c])
        kb, vb = canon(local[c])
        if {ka, kb} == {"num", "text"}:                                 # e.g. all-NULL column typed differently
            ka = kb = "text"
            va, vb = canon(lake[c].astype("object"))[1], canon(local[c].astype("object"))[1]
            va, vb = va.map(_num_text), vb.map(_num_text)
        if ka != kb:
            return False, f"column {c}: lake {lake[c].dtype}, local {local[c].dtype}"
        a[c], b[c], kinds[c] = va, vb, ka
    a, b = pd.DataFrame(a), pd.DataFrame(b)
    key = lambda d: pd.DataFrame({c: d[c].round(9) if kinds[c] == "num" else d[c] for c in cols})  # noqa: E731
    a = a.iloc[key(a).sort_values(cols, kind="stable", na_position="last").index].reset_index(drop=True)
    b = b.iloc[key(b).sort_values(cols, kind="stable", na_position="last").index].reset_index(drop=True)
    for c in cols:
        if kinds[c] == "num":
            same = np.isclose(a[c].to_numpy(), b[c].to_numpy(), rtol=RTOL, atol=ATOL, equal_nan=True)
        else:
            same = (a[c].isna() & b[c].isna()) | (a[c] == b[c]).fillna(False).to_numpy()
            same = np.asarray(same, dtype=bool)
        if not same.all():
            i = int(np.argmin(same))
            return False, f"column {c}: {int((~same).sum())} rows differ, first: lake {a[c][i]!r}, local {b[c][i]!r}"
    return True, f"{len(local)} rows, {len(cols)} columns"


def _num_text(v):
    if v is None:
        return None
    try:
        return repr(float(v))
    except (TypeError, ValueError):
        return v


def main() -> int:
    gold, silver = paths.data_dir() / "gold", paths.data_dir() / "silver"
    if not (silver / "fact_match.parquet").exists():
        print(f"FAIL  no run_local output in {paths.data_dir()}: run `make parity` (it runs run_local first)")
        return 1
    con = connect("svc_bi")
    # gold.match_live belongs to the stream (Phase 2): no batch counterpart, not compared
    lake_tables = sorted(r[0] for r in con.execute("SHOW TABLES FROM lake.gold").fetchall()
                         if r[0] != "smoke_canary" and f"gold.{r[0]}" not in STREAM_TABLES)
    local = {p.stem: p for p in gold.glob("*.parquet")}
    halves = sql_halves(silver)
    bad = 0
    for name in sorted(set(lake_tables) | set(local) | set(halves)):
        if name not in lake_tables:
            ok, detail = False, "missing in the lakehouse (run `make run`)"
        elif name not in local and name not in halves:
            ok, detail = False, "no run_local counterpart"
        else:
            ref = halves[name] if name in halves else pd.read_parquet(local[name])
            ok, detail = compare(name, con.execute(f"SELECT * FROM lake.gold.{name}").df(), ref)
            detail += "  (dbt model vs Python on silver)" if name in halves else ""
        bad += not ok
        print(f"{'PASS' if ok else 'FAIL'}  gold.{name}  -- {detail}", flush=True)
    total = len(set(lake_tables) | set(local) | set(halves))
    print(f"\nparity: {total - bad}/{total} gold tables match run_local")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
