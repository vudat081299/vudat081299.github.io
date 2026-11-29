import csv
import hashlib

import pytest

from pipelines.ingestion import zenodo_matches as zm

CONTENT = b"Season,HomeTeam\n0001,Alpha\n"
PINNED = hashlib.sha256(CONTENT).hexdigest()


def fake_get(calls):
    def get(url):
        calls.append(url)
        return CONTENT
    return get


def test_download_writes_file_and_manifest(tmp_path):
    calls = []
    row = zm.download(tmp_path / "raw", "r1", get=fake_get(calls), pinned=PINNED)
    assert calls == [zm.URL]
    assert (tmp_path / "raw" / zm.FILE_NAME).read_bytes() == CONTENT
    assert row["action"] == "downloaded" and row["sha256"] == PINNED and row["pinned_match"]
    with (tmp_path / "manifest.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1 and rows[0]["sha256"] == PINNED


def test_second_run_does_not_download_again(tmp_path):
    calls = []
    zm.download(tmp_path / "raw", "r1", get=fake_get(calls), pinned=PINNED)
    row = zm.download(tmp_path / "raw", "r2", get=fake_get(calls), pinned=PINNED)
    assert len(calls) == 1 and row["action"] == "verified"


def test_offline_never_downloads(tmp_path):
    calls = []
    with pytest.raises(SystemExit, match="--offline"):
        zm.download(tmp_path / "raw", "r1", get=fake_get(calls), pinned=PINNED, offline=True)
    assert calls == []
    zm.download(tmp_path / "raw", "r1", get=fake_get(calls), pinned=PINNED)
    row = zm.download(tmp_path / "raw", "r2", get=fake_get(calls), pinned=PINNED, offline=True)
    assert len(calls) == 1 and row["action"] == "verified"


def test_new_version_stops_and_keeps_old_file(tmp_path):
    zm.download(tmp_path / "raw", "r1", get=fake_get([]), pinned=PINNED)
    with pytest.raises(SystemExit):
        zm.download(tmp_path / "raw", "r2", force=True, get=lambda u: b"changed", pinned=PINNED)
    assert (tmp_path / "raw" / zm.FILE_NAME).read_bytes() == CONTENT
    assert not (tmp_path / "raw" / (zm.FILE_NAME[:-4] + ".part")).exists()


def test_file_changed_on_disk_is_detected(tmp_path):
    zm.download(tmp_path / "raw", "r1", get=fake_get([]), pinned=PINNED)
    (tmp_path / "raw" / zm.FILE_NAME).write_bytes(b"edited by hand")
    with pytest.raises(SystemExit):
        zm.download(tmp_path / "raw", "r2", pinned=PINNED)


def test_load_bronze_keeps_season_text_and_adds_provenance(mini_raw):
    assert mini_raw.Season.iloc[0] == "1920"
    for c in ("_source_id", "_ingested_at", "_run_id", "_schema_version", "_row_in_file"):
        assert c in mini_raw.columns
    assert list(mini_raw._row_in_file) == list(range(len(mini_raw)))
