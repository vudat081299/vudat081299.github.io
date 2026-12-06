"""Structured single-line JSON logger with run_id correlation and S3 log archival."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from pipelines.common.config import LakehouseConfig
from pipelines.common.iceberg import s3_client


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class RunLogger:
    def __init__(self, run_id: str, job: str):
        self.run_id = run_id
        self.job = job
        self._buffer: list[str] = []

    def emit(self, level: str, message: str, **fields: Any) -> dict[str, Any]:
        entry = {
            "ts": utc_now_iso(),
            "level": level.upper(),
            "run_id": self.run_id,
            "job": self.job,
            "message": message,
            **fields,
        }
        line = json.dumps(entry, default=str)
        self._buffer.append(line)
        print(line, flush=True)
        return entry

    def info(self, message: str, **fields: Any) -> dict[str, Any]:
        return self.emit("INFO", message, **fields)

    def warn(self, message: str, **fields: Any) -> dict[str, Any]:
        return self.emit("WARN", message, **fields)

    def error(self, message: str, **fields: Any) -> dict[str, Any]:
        return self.emit("ERROR", message, **fields)

    def flush_to_s3(self, principal: str = "svc_ingest", cfg: LakehouseConfig | None = None) -> str | None:
        if not self._buffer:
            return None
        cfg = cfg or LakehouseConfig.from_env()
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        key = f"logs/date={date_str}/run_id={self.run_id}_{self.job}.jsonl"
        body = ("\n".join(self._buffer) + "\n").encode("utf-8")
        s3_client(principal, cfg).put_object(Bucket=cfg.minio_bucket, Key=key, Body=body)
        return f"s3://{cfg.minio_bucket}/{key}"
