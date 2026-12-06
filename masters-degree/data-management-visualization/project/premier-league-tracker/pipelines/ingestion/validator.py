"""Generic Draft 2020-12 JSON Schema validator, drift detector, and quarantine writer."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from jsonschema import Draft202012Validator, FormatChecker

from pipelines.common.config import LakehouseConfig
from pipelines.common.iceberg import s3_client


def _build_format_checker() -> FormatChecker:
    fc = FormatChecker()

    @fc.checks("date-time", ValueError)
    def _check_datetime(value: object) -> bool:
        if not isinstance(value, str):
            return True
        if "T" not in value and "t" not in value:
            return False
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True

    return fc


@dataclass
class ValidationResult:
    valid_records: list[dict[str, Any]] = field(default_factory=list)
    rejected_records: list[dict[str, Any]] = field(default_factory=list)
    drift_fields: set[str] = field(default_factory=set)
    schema_version: str = "0.1.0"


class SchemaValidator:
    def __init__(self, schema_path: Path):
        self.schema_path = Path(schema_path)
        self.schema = json.loads(self.schema_path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(self.schema)
        self.validator = Draft202012Validator(self.schema, format_checker=_build_format_checker())
        self.known_props: set[str] = set(self.schema.get("properties", {}).keys())
        schema_id = str(self.schema.get("$id", "0.1.0"))
        self.schema_version = schema_id.rsplit("/", 1)[-1]

    def validate_batch(self, records: Iterable[dict[str, Any]]) -> ValidationResult:
        res = ValidationResult(schema_version=self.schema_version)
        for idx, rec in enumerate(records, start=1):
            extra = rec.keys() - self.known_props
            if extra:
                res.drift_fields.update(extra)
            if self.validator.is_valid(rec):
                res.valid_records.append(rec)
            else:
                errors = [
                    f"{'.'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}"
                    for e in self.validator.iter_errors(rec)
                ]
                res.rejected_records.append(
                    {
                        "row_index": rec.get("_source_row_num", idx),
                        "error_reason": "; ".join(errors[:5]),
                        "raw_record": rec,
                    }
                )
        return res


def write_quarantine(
    *,
    source_id: str,
    dataset: str,
    run_id: str,
    rejected_records: list[dict[str, Any]],
    cfg: LakehouseConfig | None = None,
    principal: str = "svc_ingest",
) -> str | None:
    if not rejected_records:
        return None
    cfg = cfg or LakehouseConfig.from_env()
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    key = f"quarantine/{source_id}/ingest_date={date_str}/run_id={run_id}/{dataset}_rejected.jsonl"
    body = ("\n".join(json.dumps(r, default=str) for r in rejected_records) + "\n").encode("utf-8")
    s3_client(principal, cfg).put_object(Bucket=cfg.minio_bucket, Key=key, Body=body)
    return f"s3://{cfg.minio_bucket}/{key}"
