"""Whole batch on one machine, no MinIO / Polaris / Dagster needed.

    python -m pipelines.run_local                       # download (once), fetch Wikipedia (cached), everything
    python -m pipelines.run_local --from-file EPL.csv   # use a CSV downloaded by hand (SHA-256 still checked)
    python -m pipelines.run_local --offline             # no network: raw CSV and Wikipedia cache must exist

Order = the Dagster asset graph: bronze -> silver -> DQ gate -> gold (BQ-1..BQ-4) -> figures -> DuckDB file.
A failing 'error' DQ rule stops the run before any gold table is written (write-audit-publish).
Outputs: data/{bronze,silver,gold}/*.parquet, data/epl_local.duckdb, results/*.csv, results/fig/*.png,
results/timings.csv, results/run_meta.json.
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import time
import uuid
from dataclasses import asdict
from importlib import metadata
from pathlib import Path

import pandas as pd

from pipelines.analytics import anom, cusum, outliers, sprt
from pipelines.common import io, paths
from pipelines.ingestion import wiki_managers, zenodo_matches
from pipelines.reporting import figures
from pipelines.transform import managers, quality, silver

PACKAGES = ["numpy", "pandas", "scipy", "pyarrow", "duckdb", "requests", "beautifulsoup4", "lxml", "matplotlib"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--from-file", type=Path)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--force", action="store_true", help="download the CSV and the Wikipedia pages again")
    a = ap.parse_args(argv)
    run_id = uuid.uuid4().hex[:12]
    timings = []

    def step(name, fn):
        t0 = time.perf_counter()
        out = fn()
        timings.append({"step": name, "seconds": round(time.perf_counter() - t0, 3)})
        print(f"[{timings[-1]['seconds']:7.2f} s] {name}")
        return out

    zargs = ["--run-id", run_id] + (["--from-file", str(a.from_file)] if a.from_file else []) \
        + (["--force"] if a.force else [])
    step("bronze: zenodo csv", lambda: zenodo_matches.main(zargs))
    step("bronze: wikipedia manager changes",
         lambda: wiki_managers.main(["--offline"] if a.offline else (["--force"] if a.force else [])))
    fact, tm = step("silver: fact_match + fact_team_match", lambda: silver.main([]))
    events, zch, per_event, per_season = step("silver: manager events + cross-check", lambda: managers.main([]))

    def dq():
        summary, rows = quality.run_rules(fact)
        summary = pd.concat([summary, pd.DataFrame([quality.manager_rule(per_season),
                                                    quality.referee_rule(fact)])], ignore_index=True)
        io.write(summary, "gold", "dq_results")
        io.write(rows, "gold", "dq_rows")
        res = paths.results()
        summary.to_csv(res / "dq_report.csv", index=False)
        rows.to_csv(res / "dq_rows.csv", index=False)
        quality.referee_name_variants(fact).to_csv(res / "dq_referee_variants.csv", index=False)
        per_season.to_csv(res / "manager_crosscheck_by_season.csv", index=False)
        per_event.to_csv(res / "manager_crosscheck_events.csv", index=False)
        zch.to_csv(res / "zenodo_manager_changes.csv", index=False)
        return summary

    summary = step("dq gate", dq)
    print(summary[["rule_id", "severity", "violations"]].to_string(index=False))
    if len(quality.blocking(summary)):
        print(f"STOP: blocking rules failed {list(quality.blocking(summary).rule_id)}; gold not built")
        return 1
    step("gold: BQ-1 outliers", lambda: outliers.main([]))
    step("gold: BQ-2 ANOM", lambda: anom.main([]))
    step("gold: BQ-3 CUSUM", lambda: cusum.main([]))
    step("gold: BQ-4 SPRT", lambda: sprt.main([]))
    step("figures", lambda: figures.main([]))
    step("duckdb export", lambda: io.export_duckdb())
    res = paths.results()
    pd.DataFrame(timings).to_csv(res / "timings.csv", index=False)
    manifest = pd.read_csv(paths.layer("bronze") / "manifest.csv").iloc[-1].to_dict()
    meta = {"run_id": run_id, "python": platform.python_version(),
            "packages": {p: metadata.version(p) for p in PACKAGES},
            "zenodo": {k: manifest[k] for k in ("file", "bytes", "sha256", "pinned_match")},
            "params": {"bq1": asdict(outliers.Params()), "bq2": asdict(anom.Params()),
                       "bq3": asdict(cusum.Params()), "bq4": asdict(sprt.Params())},
            "total_seconds": round(sum(t["seconds"] for t in timings), 2)}
    (res / "run_meta.json").write_text(json.dumps(meta, indent=2, default=str))
    print(f"done in {meta['total_seconds']} s, run_id {run_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
