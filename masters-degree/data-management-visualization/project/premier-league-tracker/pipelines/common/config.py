"""Environment and Polaris/MinIO credential configuration."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LakehouseConfig:
    polaris_url: str
    polaris_realm: str
    polaris_catalog: str
    polaris_creds_file: Path
    minio_endpoint: str
    minio_bucket: str
    minio_region: str
    data_dir: Path
    contracts_dir: Path

    @classmethod
    def from_env(cls) -> "LakehouseConfig":
        return cls(
            polaris_url=os.environ.get("POLARIS_URL", "http://polaris:8181").rstrip("/"),
            polaris_realm=os.environ.get("POLARIS_REALM", "POLARIS"),
            polaris_catalog=os.environ.get("POLARIS_CATALOG", "epl_lakehouse"),
            polaris_creds_file=Path(os.environ.get("POLARIS_CREDS_FILE", "/runtime/polaris_creds.json")),
            minio_endpoint=os.environ.get("MINIO_ENDPOINT", "http://minio:9000").rstrip("/"),
            minio_bucket=os.environ.get("MINIO_BUCKET", "epl-warehouse"),
            minio_region=os.environ.get("MINIO_REGION", "us-east-1"),
            data_dir=Path(os.environ.get("DATA_DIR", "/data/raw")),
            contracts_dir=Path(os.environ.get("CONTRACTS_DIR", "/app/contracts")),
        )

    def polaris_credentials(self, principal: str) -> tuple[str, str]:
        creds = json.loads(self.polaris_creds_file.read_text(encoding="utf-8"))
        if principal not in creds:
            raise KeyError(f"Principal '{principal}' not found in {self.polaris_creds_file}")
        entry = creds[principal]
        return entry["clientId"], entry["clientSecret"]

    def s3_credentials(self, role: str) -> tuple[str, str]:
        mapping = {
            "svc_ingest": ("MINIO_INGEST_KEY", "MINIO_INGEST_SECRET"),
            "svc_transform": ("MINIO_TRANSFORM_KEY", "MINIO_TRANSFORM_SECRET"),
            "svc_bi": ("MINIO_BI_KEY", "MINIO_BI_SECRET"),
        }
        if role not in mapping:
            raise KeyError(f"Unknown S3 role '{role}'")
        k_env, s_env = mapping[role]
        return os.environ[k_env], os.environ[s_env]
