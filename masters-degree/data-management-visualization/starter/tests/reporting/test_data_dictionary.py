"""Data dictionary generator: profile by hand, every sample column described, unknown columns marked unclear."""
from pathlib import Path

import numpy as np
import pandas as pd

from pipelines.reporting import data_dictionary as dd

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


def test_profile_by_hand():
    raw = pd.DataFrame({"Season": ["0001", "0001", "1920", "1920"],
                        "Round": [1.0, 2.0, 1.0, 2.0],
                        "XGHome": [np.nan, np.nan, 1.25, np.nan],
                        "VAR": ["No", "No", "Yes", "Yes"],
                        "Mystery": ["a", "b", "a", "b"]})
    p = dd.profile(raw).set_index("column")
    assert p.loc["Round", "type"] == "integer, written 1.0" and p.loc["Round", "values"] == "1..2"
    assert p.loc["XGHome", "type"] == "decimal" and p.loc["XGHome", "non_null_pct"] == 25.0
    assert p.loc["XGHome", "seasons"] == "1/2: 2019-20..2019-20" and p.loc["Season", "seasons"] == "2/2"
    assert p.loc["VAR", "type"] == "Yes/No" and p.loc["VAR", "values"] == "Yes 2"
    md = dd.render(dd.profile(raw), {"file": "x.csv", "bytes": 1, "sha256": "0" * 64, "rows": 4, "seasons": "s"})
    assert "| `Mystery` |" in md and "| unclear |" in md and "Unclear: `Mystery`" in md


def test_every_sample_column_is_described():
    raw = pd.read_csv(SAMPLES / "zenodo_mini.csv", dtype={"Season": str})
    assert set(raw.columns) <= set(dd.MEANING)
    assert len(dd.MEANING) == 85
    md = dd.render(dd.profile(raw), {"file": "x.csv", "bytes": 1, "sha256": "0" * 64, "rows": len(raw), "seasons": "s"})
    assert md.count("\n| ") == len(raw.columns) + 1          # header row + one row per column
    assert "unclear" not in md
    assert "Ref A" not in md and "Coach A1" not in md        # free-text names are never printed
