"""Landing zone (byte copy + checksum, once per content) and the row contract that sends broken rows to quarantine."""
import json
from pathlib import Path

import pytest

from pipelines.common import paths
from pipelines.ingestion import landing, zenodo_matches

SAMPLES = Path(__file__).resolve().parents[2] / "samples"
MINI = SAMPLES / "zenodo_mini.csv"


def test_land_copies_bytes_once_per_content():
    sha = zenodo_matches.sha256_file(MINI)
    first = landing.land(MINI, "DS-01", "r1", sha)
    second = landing.land(MINI, "DS-01", "r2", sha)
    assert first["action"] == "landed" and second["action"] == "already landed"
    files = list((paths.data_dir() / "landing" / "DS-01").glob("ingest_date=*/zenodo_mini.csv"))
    assert len(files) == 1 and files[0].read_bytes() == MINI.read_bytes()
    assert (files[0].parent / "zenodo_mini.csv.sha256").read_text().startswith(sha)


def test_schema_file_is_valid_json_and_names_every_sample_column():
    schema = landing.load_schema("zenodo_matches")
    header = MINI.read_text(encoding="utf-8").splitlines()[0].split(",")
    assert set(schema["required"]) <= set(header)
    assert set(schema["required"]) == set(schema["properties"])


def test_good_rows_pass_and_a_broken_row_goes_to_quarantine(mini_raw):
    schema = landing.load_schema("zenodo_matches")
    good, rejected = landing.split_rows(mini_raw, schema, "test")
    assert len(good) == len(mini_raw) and rejected.empty
    broken = mini_raw.copy()
    broken.loc[3, "Result"] = "X"            # not H / D / A
    broken.loc[5, "HomeGoal"] = -1           # negative count
    good, rejected = landing.split_rows(broken, schema, "test")
    assert len(good) == len(mini_raw) - 2
    assert list(rejected._row_in_file) == [3, 5]
    assert "Result" in rejected.error_reason[0] and "HomeGoal" in rejected.error_reason[1]
    assert json.loads(rejected.raw_json[0])["Result"] == "X"
    assert len(good) + len(rejected) == len(broken)          # nothing silently lost


def test_a_missing_column_stops_the_file(mini_raw):
    with pytest.raises(SystemExit, match="columns missing"):
        landing.split_rows(mini_raw.drop(columns=["Referee"]), landing.load_schema("zenodo_matches"), "test")


def test_time_typo_is_not_structural(mini_raw):
    """'18:30:' is repaired in silver and counted by DQ-108, so the contract lets it through."""
    row = mini_raw.copy()
    row.loc[0, "Time"] = "18:30:"
    good, rejected = landing.split_rows(row, landing.load_schema("zenodo_matches"), "test")
    assert rejected.empty
