"""Read/write layer tables as Parquet. Only CLI entry points and the runner call these;
compute functions in pipelines/analytics never touch files."""
from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from pipelines.common import paths


def write(df: pd.DataFrame, layer: str, name: str) -> Path:
    p = paths.layer(layer) / f"{name}.parquet"
    tmp = p.with_suffix(".tmp")
    df.to_parquet(tmp, index=False)
    tmp.replace(p)                       # atomic swap: readers never see half a file
    return p


def read(layer: str, name: str) -> pd.DataFrame:
    p = paths.data_dir() / layer / f"{name}.parquet"
    if not p.exists():
        raise FileNotFoundError(f"{p} missing: run the step that builds {layer}.{name} first")
    return pd.read_parquet(p)


def export_duckdb(db_path: Path | None = None) -> Path:
    """One DuckDB file with a table per Parquet file, schema = layer (bronze/silver/gold, and ops when a Dagster
    lite run wrote data/ops/). Stand-in for the read-only serving cache described in the architecture (svc_bi);
    the lite Superset (`make up-lite`) opens it read-only."""
    db_path = db_path or paths.data_dir() / "epl_local.duckdb"
    tmp = db_path.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = duckdb.connect(str(tmp))
    for layer in ("bronze", "silver", "gold", "ops"):
        d = paths.data_dir() / layer
        if not d.exists():
            continue
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {layer}")
        for f in sorted(d.glob("*.parquet")):
            con.execute(f"CREATE OR REPLACE TABLE {layer}.{f.stem} AS SELECT * FROM read_parquet('{f.as_posix()}')")
    con.close()
    tmp.replace(db_path)
    return db_path
