"""Unified CLI runner to ingest DS-01..DS-06 into Polaris Bronze Iceberg tables as svc_ingest."""
from __future__ import annotations

import argparse
import sys
import uuid
from datetime import datetime, timezone

from pipelines.common.config import LakehouseConfig
from pipelines.common.iceberg import connect_polaris
from pipelines.ingestion import (
    ingest_espn,
    ingest_football_data,
    ingest_fpl_api,
    ingest_statsbomb,
    ingest_vaastav,
    ingest_zenodo,
)
from pipelines.ingestion.base import IngestSummary

INGESTORS = {
    "DS-01": ingest_zenodo.ingest,
    "DS-02": ingest_football_data.ingest,
    "DS-03": ingest_vaastav.ingest,
    "DS-04": ingest_fpl_api.ingest,
    "DS-05": ingest_statsbomb.ingest,
    "DS-06": ingest_espn.ingest,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate and load DS-01..DS-06 into Polaris Bronze")
    parser.add_argument(
        "--sources",
        default="DS-01,DS-02,DS-03,DS-04,DS-05,DS-06",
        help="Comma-separated source IDs (DS-01..DS-06)",
    )
    parser.add_argument(
        "--force-append",
        action="store_true",
        help="Bypass idempotency checks and append even if partition keys already exist",
    )
    parser.add_argument("--run-id", default=None, help="Optional correlation run_id")
    args = parser.parse_args(argv)

    selected = [s.strip() for s in args.sources.split(",") if s.strip()]
    unknown = [s for s in selected if s not in INGESTORS]
    if unknown:
        print(f"Unknown source IDs: {unknown}. Valid: {list(INGESTORS)}", file=sys.stderr)
        return 2

    run_id = args.run_id or f"bronze_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_{uuid.uuid4().hex[:8]}"
    cfg = LakehouseConfig.from_env()
    con = connect_polaris("svc_ingest", cfg=cfg)

    all_summaries: list[IngestSummary] = []
    failed = False
    try:
        for src in selected:
            try:
                summaries = INGESTORS[src](con, cfg, run_id=run_id, force_append=args.force_append)
                all_summaries.extend(summaries)
                for s in summaries:
                    if s.status == "failed":
                        failed = True
            except Exception as exc:
                failed = True
                all_summaries.append(
                    IngestSummary(
                        source_id=src,
                        dataset=f"bronze.{src}",
                        status="failed",
                        error_message=str(exc),
                    )
                )
                print(f"[ERROR] {src} failed: {exc}", file=sys.stderr, flush=True)
    finally:
        con.close()

    print(f"\n=== Bronze Ingestion Summary (run_id={run_id}) ===")
    for s in all_summaries:
        extra = f" quarantine={s.quarantine_uri}" if s.quarantine_uri else ""
        err = f" error={s.error_message}" if s.error_message else ""
        print(
            f"  {s.source_id} | {s.dataset:34s} | {s.status:22s} | "
            f"in={s.records_in:>7,d} out={s.records_out:>7,d} rej={s.records_rejected:>5,d} "
            f"drift={len(s.drift_fields):>3d} ({s.duration_s:.2f}s){extra}{err}"
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
