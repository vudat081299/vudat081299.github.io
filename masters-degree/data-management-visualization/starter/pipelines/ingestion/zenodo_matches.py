"""DS-01 · Zenodo match CSV -> bronze.

    python -m pipelines.ingestion.zenodo_matches                 # download once, then only verify
    python -m pipelines.ingestion.zenodo_matches --force         # download again
    python -m pipelines.ingestion.zenodo_matches --from-file X   # use a file downloaded by hand
    python -m pipelines.ingestion.zenodo_matches --offline       # never download: the raw file must exist

Never overwrites an existing raw file unless --force. Every download or verification appends one row to
data/bronze/manifest.csv (url, bytes, sha256, time, run id). A file whose SHA-256 differs from the pinned
version stops the run: a new dataset version must be reviewed (schema, row count) before it is accepted
with --accept-new-version.
Then the raw file is copied to the landing zone and every row is checked against
contracts/schemas/zenodo_matches.schema.json (pipelines/ingestion/landing.py): rows that break it go to
quarantine.zenodo_matches_rejected, the rest to bronze. Dagster: asset `bronze_zenodo_matches` does the same.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import shutil
import sys
import uuid
from pathlib import Path
from typing import Callable

import pandas as pd

from pipelines.common import io, paths
from pipelines.common.http_client import PoliteSession
from pipelines.ingestion import landing

SOURCE_ID = "DS-01"
RECORD = "22055597"
FILE_NAME = "EPL_Match_Data_2000_2026.csv"
URL = f"https://zenodo.org/api/records/{RECORD}/files/{FILE_NAME}/content"
PINNED_SHA256 = "ad2fd638047e4c7fe4a46ff19e9ac8d841096acbb6d7e412336fec30996b79b3"   # v1.1.0
SCHEMA_VERSION = "zenodo-22055597-v1.1.0"
MANIFEST_FIELDS = ["source_id", "file", "url", "action", "bytes", "sha256", "pinned_match", "at_utc", "run_id"]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def append_manifest(row: dict, manifest: Path) -> None:
    new = not manifest.exists()
    with manifest.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


def download(raw_dir: Path, run_id: str, force: bool = False, from_file: Path | None = None,
             get: Callable[[str], bytes] | None = None, accept_new_version: bool = False,
             pinned: str = PINNED_SHA256, offline: bool = False) -> dict:
    """Make sure raw_dir/FILE_NAME exists and is the pinned version; return the manifest row."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    dest = raw_dir / FILE_NAME
    action = "verified"
    if offline and from_file is None and (force or not dest.exists()):
        raise SystemExit(f"--offline: {dest} is missing and no download is allowed; pass --from-file <EPL.csv>.")
    if from_file is not None and (force or not dest.exists()):
        tmp = dest.with_suffix(".part")
        shutil.copyfile(from_file, tmp)
        action = "copied"
    elif force or not dest.exists():
        if get is None:
            s = PoliteSession()
            get = lambda u: s.get(u).content            # noqa: E731
        tmp = dest.with_suffix(".part")
        tmp.write_bytes(get(URL))
        action = "downloaded"
    if action != "verified":
        digest = sha256_file(tmp)
        if digest != pinned and not accept_new_version:
            tmp.unlink()
            raise SystemExit(f"SHA-256 {digest} != pinned {pinned}: new dataset version? Review it, then "
                             f"rerun with --accept-new-version. Existing file left untouched.")
        tmp.replace(dest)
    digest = sha256_file(dest)
    row = {"source_id": SOURCE_ID, "file": dest.name, "url": URL, "action": action,
           "bytes": dest.stat().st_size, "sha256": digest, "pinned_match": digest == pinned,
           "at_utc": _now(), "run_id": run_id}
    append_manifest(row, raw_dir.parent / "manifest.csv")
    if digest != pinned and not accept_new_version:
        raise SystemExit(f"{dest} has SHA-256 {digest}, pinned {pinned}: file changed on disk.")
    return row


def load_bronze(csv_path: Path, run_id: str) -> pd.DataFrame:
    """Raw CSV -> DataFrame, every column kept as delivered, plus provenance columns."""
    df = pd.read_csv(csv_path, dtype={"Season": str})
    df["_source_id"] = SOURCE_ID
    df["_ingested_at"] = _now()
    df["_run_id"] = run_id
    df["_schema_version"] = SCHEMA_VERSION
    df["_row_in_file"] = range(len(df))          # file order is used by DQ-106
    return df


def main(argv: list[str] | None = None) -> pd.DataFrame:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--from-file", type=Path)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--accept-new-version", action="store_true")
    ap.add_argument("--run-id", default=uuid.uuid4().hex[:12])
    a = ap.parse_args(argv)
    raw = paths.layer("bronze") / "raw"
    row = download(raw, a.run_id, force=a.force, from_file=a.from_file, accept_new_version=a.accept_new_version,
                   offline=a.offline)
    print(f"{row['action']}: {row['file']} {row['bytes']} bytes sha256={row['sha256']}")
    landed = landing.land(raw / FILE_NAME, SOURCE_ID, a.run_id, row["sha256"])
    print(f"landing: {landed['action']} {landed['path']}")
    df, rejected = landing.split_rows(load_bronze(raw / FILE_NAME, a.run_id), landing.load_schema("zenodo_matches"), a.run_id)
    io.write(df, "bronze", "zenodo_matches_raw")
    if len(rejected):
        io.write(rejected, "quarantine", "zenodo_matches_rejected")
    print(f"bronze.zenodo_matches_raw: {len(df)} rows x {df.shape[1]} columns; quarantine: {len(rejected)} rows")
    return df


if __name__ == "__main__":
    main(sys.argv[1:])
