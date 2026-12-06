#!/usr/bin/env python3
"""Fetch public EPL batch datasets (DS-01..DS-06) into gitignored `data/raw/` with SHA-256 manifest.

Runs on the host (internet access), keeping the internal Docker Lakehouse network air-gapped.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

DATA_ROOT = Path(__file__).resolve().parents[2] / "data" / "raw"

SEASONS_4DIGIT = [f"{y:02d}{(y + 1) % 100:02d}" for y in range(0, 26)]  # 0001..2526
VAASTAV_SEASONS = [
    "2016-17", "2017-18", "2018-19", "2019-20", "2020-21",
    "2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, dest: Path, force: bool = False, delay_s: float = 0.4) -> dict:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return {
            "path": str(dest.relative_to(DATA_ROOT)),
            "url": url,
            "bytes": dest.stat().st_size,
            "sha256": sha256_file(dest),
            "status": "cached",
        }
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(1, 4):
        p = subprocess.run(
            ["curl", "-fsSL", "-A", "epl-lakehouse-research/0.3", "--max-time", "60", "-o", str(tmp), url],
            capture_output=True,
            text=True,
        )
        if p.returncode == 0 and tmp.exists() and tmp.stat().st_size > 0:
            tmp.replace(dest)
            time.sleep(delay_s)
            return {
                "path": str(dest.relative_to(DATA_ROOT)),
                "url": url,
                "bytes": dest.stat().st_size,
                "sha256": sha256_file(dest),
                "status": "downloaded",
            }
        if tmp.exists():
            tmp.unlink()
        if attempt < 3:
            time.sleep(attempt * 1.5)
    return {
        "path": str(dest.relative_to(DATA_ROOT)),
        "url": url,
        "bytes": 0,
        "sha256": None,
        "status": f"failed: {p.stderr.strip()[:160]}",
    }


def build_jobs(selected: set[str]) -> list[tuple[str, str, Path]]:
    jobs: list[tuple[str, str, Path]] = []
    if "DS-01" in selected:
        jobs.append((
            "DS-01",
            "https://zenodo.org/api/records/22055597/files/EPL_Match_Data_2000_2026.csv/content",
            DATA_ROOT / "DS-01" / "EPL_Match_Data_2000_2026.csv",
        ))
    if "DS-02" in selected:
        for s in SEASONS_4DIGIT:
            jobs.append((
                "DS-02",
                f"https://www.football-data.co.uk/mmz4281/{s}/E0.csv",
                DATA_ROOT / "DS-02" / f"{s}_E0.csv",
            ))
    if "DS-03" in selected:
        for s in VAASTAV_SEASONS:
            jobs.append((
                "DS-03",
                f"https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data/{s}/gws/merged_gw.csv",
                DATA_ROOT / "DS-03" / f"{s}_merged_gw.csv",
            ))
    if "DS-04" in selected:
        jobs.append(("DS-04", "https://fantasy.premierleague.com/api/bootstrap-static/", DATA_ROOT / "DS-04" / "bootstrap_static.json"))
        jobs.append(("DS-04", "https://fantasy.premierleague.com/api/fixtures/", DATA_ROOT / "DS-04" / "fixtures.json"))
    if "DS-05" in selected:
        jobs.append(("DS-05", "https://raw.githubusercontent.com/statsbomb/open-data/master/data/matches/2/27.json", DATA_ROOT / "DS-05" / "matches_2015_16.json"))
        jobs.append(("DS-05", "https://raw.githubusercontent.com/statsbomb/open-data/master/data/matches/2/44.json", DATA_ROOT / "DS-05" / "matches_2003_04.json"))
    if "DS-06" in selected:
        jobs.append(("DS-06", "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/teams", DATA_ROOT / "DS-06" / "teams.json"))
        jobs.append(("DS-06", "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard", DATA_ROOT / "DS-06" / "scoreboard.json"))
    return jobs


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch EPL batch datasets (DS-01..DS-06) into data/raw/")
    parser.add_argument("--sources", default="DS-01,DS-02,DS-03,DS-04,DS-05,DS-06", help="Comma-separated source IDs")
    parser.add_argument("--force", action="store_true", help="Re-download existing files")
    args = parser.parse_args()

    selected = {s.strip() for s in args.sources.split(",") if s.strip()}
    jobs = build_jobs(selected)
    DATA_ROOT.mkdir(parents=True, exist_ok=True)

    results = []
    failed = 0
    for source_id, url, dest in jobs:
        rec = {"source_id": source_id, **download(url, dest, force=args.force)}
        results.append(rec)
        tag = "OK  " if rec["status"] in ("downloaded", "cached") else "WARN"
        if tag == "WARN":
            failed += 1
        print(f"[{tag}] {source_id} {rec['path']:38s} {rec['bytes']:>10,d}B ({rec['status']})", flush=True)

    manifest = {
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": sorted(selected),
        "total_files": len(results),
        "failed_files": failed,
        "total_bytes": sum(r["bytes"] for r in results),
        "files": results,
    }
    manifest_path = DATA_ROOT / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"\nManifest written -> {manifest_path} ({manifest['total_bytes'] / 1e6:.2f} MB, {failed} failed)")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
