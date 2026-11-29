"""Landing zone and the row contract of a source, before anything reaches bronze.

    land(file, source_id, run_id)      copy the raw file, byte for byte, to
                                       data/landing/<source_id>/ingest_date=YYYY-MM-DD/<file> + <file>.sha256;
                                       a file whose SHA-256 is already landed is not copied again
    split_rows(df, schema, run_id)     (good rows, rejected rows): a row that breaks the JSON schema in contracts/schemas/
                                       goes to quarantine with error_reason; a missing column stops the whole file

The check is a small subset of JSON Schema (type, required, enum, minimum, maximum, minLength, pattern), enough for a
CSV row; no extra package. Landing stays on the starter's own disk (data/ is mounted in the containers): only Polaris
holds MinIO credentials, so nothing else writes to the bucket.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import shutil
from pathlib import Path

import pandas as pd

from pipelines.common import paths

CONTRACTS = Path(__file__).resolve().parents[2] / "contracts" / "schemas"


def load_schema(name: str) -> dict:
    return json.loads((CONTRACTS / f"{name}.schema.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- landing
def land(file: Path, source_id: str, run_id: str, sha256: str) -> dict:
    """Copy `file` into the landing zone unless the same bytes (SHA-256) were landed before; return what happened."""
    root = paths.layer("landing") / source_id
    for old in root.glob(f"ingest_date=*/{file.name}.sha256"):
        if old.read_text().split()[0] == sha256:
            return {"action": "already landed", "path": str(old.with_suffix("")), "run_id": run_id}
    day = root / f"ingest_date={dt.datetime.now(dt.timezone.utc):%Y-%m-%d}"
    day.mkdir(parents=True, exist_ok=True)
    dest = day / file.name
    tmp = dest.with_suffix(dest.suffix + ".part")
    shutil.copyfile(file, tmp)
    tmp.replace(dest)
    (day / f"{file.name}.sha256").write_text(f"{sha256}  {file.name}  run_id={run_id}\n")
    return {"action": "landed", "path": str(dest), "run_id": run_id}


# ---------------------------------------------------------------- row contract
def _missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v)) or v is pd.NA or v is pd.NaT


def _is(v, t: str) -> bool:
    if t == "null":
        return _missing(v)
    if _missing(v):
        return False
    if t == "string":
        return isinstance(v, str)
    if t == "integer":
        if isinstance(v, str):
            return re.fullmatch(r"-?\d+(\.0+)?", v.strip()) is not None
        return isinstance(v, (int, float)) and not isinstance(v, bool) and float(v).is_integer()
    if t == "number":
        if isinstance(v, str):
            try:
                float(v)
                return True
            except ValueError:
                return False
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    raise ValueError(f"schema type {t} not supported")


def row_errors(row: dict, schema: dict) -> list[str]:
    out = []
    for col, rule in schema["properties"].items():
        v = row.get(col)
        types = rule.get("type")
        if types is not None:
            types = [types] if isinstance(types, str) else types
            if not any(_is(v, t) for t in types):
                out.append(f"{col}: {v!r} is not {' or '.join(types)}")
                continue
        if "enum" in rule and not any((_missing(v) and e is None) or v == e for e in rule["enum"]):
            out.append(f"{col}: {v!r} not in {rule['enum']}")
            continue
        if _missing(v):
            continue
        if "minimum" in rule and float(v) < rule["minimum"]:
            out.append(f"{col}: {v!r} < {rule['minimum']}")
        if "maximum" in rule and float(v) > rule["maximum"]:
            out.append(f"{col}: {v!r} > {rule['maximum']}")
        if "minLength" in rule and len(str(v).strip()) < rule["minLength"]:
            out.append(f"{col}: empty")
        if "pattern" in rule and not re.search(rule["pattern"], str(v)):
            out.append(f"{col}: {v!r} does not match {rule['pattern']}")
    return out


def split_rows(df: pd.DataFrame, schema: dict, run_id: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Bronze rows that keep the contract, and the rejected ones (provenance + error_reason + the raw row as JSON)."""
    missing = [c for c in schema["required"] if c not in df.columns]
    if missing:
        raise SystemExit(f"{schema['title']}: columns missing {missing}; the file is not loaded")
    errors = [row_errors(r, schema) for r in df[list(schema["properties"])].to_dict("records")]
    bad = pd.Series([bool(e) for e in errors], index=df.index)
    raw_cols = [c for c in df.columns if not c.startswith("_")]
    rejected = pd.DataFrame({
        "_source_id": df.loc[bad, "_source_id"] if "_source_id" in df else None,
        "_run_id": run_id,
        "_row_in_file": df.loc[bad, "_row_in_file"] if "_row_in_file" in df else df.index[bad],
        "error_reason": ["; ".join(e) for e, b in zip(errors, bad) if b],
        "raw_json": [json.dumps({k: (None if _missing(v) else v) for k, v in r.items()}, default=str)
                     for r in df.loc[bad, raw_cols].to_dict("records")],
    }).reset_index(drop=True)
    return df.loc[~bad].reset_index(drop=True), rejected
