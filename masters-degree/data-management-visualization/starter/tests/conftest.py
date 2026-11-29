"""Shared fixtures. Tests run offline: they read samples/ (self-made) and write to a pytest tmp dir.
Tier 3 tests (tests/test_real_data.py) read data/ and are skipped when the batch has not been run."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from pipelines.ingestion.zenodo_matches import load_bronze
from pipelines.transform import silver

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


@pytest.fixture(autouse=True)
def isolated_dirs(tmp_path, monkeypatch):
    """No test ever writes into the real data/ or results/ folders."""
    monkeypatch.setenv("EPL_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("EPL_RESULTS_DIR", str(tmp_path / "results"))


@pytest.fixture
def mini_raw() -> pd.DataFrame:
    return load_bronze(SAMPLES / "zenodo_mini.csv", run_id="test")


@pytest.fixture
def mini_fact(mini_raw) -> pd.DataFrame:
    return silver.build_fact_match(mini_raw)


@pytest.fixture
def mini_team_match(mini_fact) -> pd.DataFrame:
    return silver.build_team_match(mini_fact)


@pytest.fixture
def wiki_html() -> str:
    return (SAMPLES / "wiki_managerial_changes.html").read_text(encoding="utf-8")
