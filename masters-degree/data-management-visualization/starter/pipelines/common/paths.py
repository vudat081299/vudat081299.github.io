"""Local folders that stand in for the lakehouse namespaces until MinIO + Polaris are up.

data/bronze  -> Iceberg namespace `bronze`   (raw file + parsed raw tables, append-only)
data/silver  -> Iceberg namespace `silver`   (conformed tables)
data/gold    -> Iceberg namespace `gold`     (one table per business question)
data/cache   -> raw HTML from Wikipedia (never committed)
results/     -> CSV + PNG for the report

Override with env vars EPL_DATA_DIR and EPL_RESULTS_DIR (tests point them at a tmp dir).
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def data_dir() -> Path:
    return Path(os.environ.get("EPL_DATA_DIR", ROOT / "data"))


def results_dir() -> Path:
    return Path(os.environ.get("EPL_RESULTS_DIR", ROOT / "results"))


def layer(name: str) -> Path:
    """name in {'bronze', 'silver', 'gold', 'cache'}; created on first use."""
    p = data_dir() / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def results(sub: str = "") -> Path:
    p = results_dir() / sub if sub else results_dir()
    p.mkdir(parents=True, exist_ok=True)
    return p
