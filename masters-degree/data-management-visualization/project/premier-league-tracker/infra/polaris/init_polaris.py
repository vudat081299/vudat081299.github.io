#!/usr/bin/env python3
"""Idempotent Apache Polaris bootstrap: catalog, 5 Medallion namespaces, 3 RBAC principals.

Polaris 1.9.x / DuckDB 2.0.x / pyiceberg 0.12.x notes:
  - OAuth2 token endpoint is `/api/catalog/v1/oauth/tokens`
  - Writers require TABLE_CREATE + TABLE_WRITE_DATA for vended-credential delegation
  - Principal credentials are shown once at creation and saved to `infra/.runtime/polaris_creds.json`;
    `infra/.runtime/bi/polaris_creds.json` holds svc_bi only and is the one Superset mounts
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = os.environ.get("POLARIS_URL", "http://polaris:8181").rstrip("/")
REALM = os.environ.get("POLARIS_REALM", "POLARIS")
CATALOG = os.environ.get("POLARIS_CATALOG", "epl_lakehouse")
ROOT_ID = os.environ.get("POLARIS_ROOT_CLIENT", "root")
ROOT_SECRET = os.environ.get("POLARIS_ROOT_SECRET", "")
BUCKET = os.environ.get("MINIO_BUCKET", "epl-warehouse")
S3_ENDPOINT = os.environ.get("MINIO_CLIENT_ENDPOINT", "http://minio:9000")
S3_ENDPOINT_INTERNAL = os.environ.get("MINIO_INTERNAL_ENDPOINT", "http://minio:9000")
S3_REGION = os.environ.get("MINIO_REGION", "us-east-1")
CREDS_FILE = Path(os.environ.get("POLARIS_CREDS_FILE", "/runtime/polaris_creds.json"))

NAMESPACES = ("bronze", "silver", "gold_staging", "gold", "ops")

# Strict namespace-scoped RBAC per docs/03-architecture/architecture.md §2.5
NS_READ = ("NAMESPACE_READ_PROPERTIES", "TABLE_LIST", "TABLE_READ_DATA", "TABLE_READ_PROPERTIES")
NS_WRITE = NS_READ + ("TABLE_CREATE", "TABLE_WRITE_DATA")
NS_RW_DROP = NS_WRITE + ("TABLE_DROP",)

ROLE_SPECS = {
    "svc_ingest": {
        "principal_role": "role_ingest",
        "catalog_role": "cat_ingest",
        "catalog_grants": ("CATALOG_READ_PROPERTIES", "NAMESPACE_LIST"),
        "namespace_grants": {
            "bronze": NS_WRITE,
            "ops": NS_WRITE,
        },
    },
    "svc_transform": {
        "principal_role": "role_transform",
        "catalog_role": "cat_transform",
        "catalog_grants": ("CATALOG_READ_PROPERTIES", "NAMESPACE_LIST"),
        "namespace_grants": {
            "bronze": NS_READ,
            "silver": NS_RW_DROP,
            "gold_staging": NS_RW_DROP,
            "gold": NS_RW_DROP,
            "ops": NS_WRITE,
        },
    },
    "svc_bi": {
        "principal_role": "role_bi",
        "catalog_role": "cat_bi",
        "catalog_grants": ("CATALOG_READ_PROPERTIES", "NAMESPACE_LIST"),
        "namespace_grants": {
            "gold": NS_READ,
            "ops": NS_READ,
        },
    },
}


def http(method: str, url: str, body: dict | None = None, headers: dict | None = None, form: bool = False):
    hdrs = dict(headers or {})
    if form:
        data = urllib.parse.urlencode(body or {}).encode()
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    else:
        data = json.dumps(body).encode() if body is not None else None
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method)
    for k, v in hdrs.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            return exc.code, json.loads(raw)
        except Exception:
            return exc.code, raw.decode(errors="replace")


def wait_for_polaris(timeout_s: int = 90) -> str:
    deadline = time.time() + timeout_s
    last_err = None
    while time.time() < deadline:
        try:
            st, tok = http(
                "POST",
                f"{BASE}/api/catalog/v1/oauth/tokens",
                {
                    "grant_type": "client_credentials",
                    "client_id": ROOT_ID,
                    "client_secret": ROOT_SECRET,
                    "scope": "PRINCIPAL_ROLE:ALL",
                },
                {"Polaris-Realm": REALM},
                form=True,
            )
            if st == 200 and isinstance(tok, dict) and tok.get("access_token"):
                return tok["access_token"]
            last_err = f"HTTP {st}: {tok}"
        except Exception as exc:
            last_err = repr(exc)
        time.sleep(2)
    raise RuntimeError(f"Polaris did not become ready within {timeout_s}s: {last_err}")


def expect(label: str, status: int, ok_codes: tuple[int, ...], body) -> None:
    if status not in ok_codes:
        raise RuntimeError(f"{label} failed (HTTP {status}): {body}")
    print(f"[polaris-init] OK  {label} (HTTP {status})")


def main() -> int:
    if not ROOT_SECRET:
        print("ERROR: POLARIS_ROOT_SECRET is not set", file=sys.stderr)
        return 1

    token = wait_for_polaris()
    auth = {"Authorization": f"Bearer {token}", "Polaris-Realm": REALM}

    # 1. Create catalog
    st, resp = http(
        "POST",
        f"{BASE}/api/management/v1/catalogs",
        {
            "name": CATALOG,
            "type": "INTERNAL",
            "readOnly": False,
            "properties": {"default-base-location": f"s3://{BUCKET}/warehouse"},
            "storageConfigInfo": {
                "storageType": "S3",
                "allowedLocations": [f"s3://{BUCKET}/"],
                "endpoint": S3_ENDPOINT,
                "endpointInternal": S3_ENDPOINT_INTERNAL,
                "pathStyleAccess": True,
                "region": S3_REGION,
            },
        },
        auth,
    )
    expect(f"catalog:{CATALOG}", st, (201, 409), resp)

    # 2. Ensure root catalog_admin can create namespaces via Iceberg REST API
    for ns in NAMESPACES:
        st, resp = http("POST", f"{BASE}/api/catalog/v1/{CATALOG}/namespaces", {"namespace": [ns]}, auth)
        expect(f"namespace:{ns}", st, (200, 201, 409), resp)

    # 3. Provision 3 principals, roles, and grants
    saved = json.loads(CREDS_FILE.read_text(encoding="utf-8")) if CREDS_FILE.exists() else {}

    for principal, spec in ROLE_SPECS.items():
        st, resp = http("POST", f"{BASE}/api/management/v1/principals", {"principal": {"name": principal, "properties": {}}}, auth)
        expect(f"principal:{principal}", st, (201, 409), resp)
        if st == 201 and isinstance(resp, dict) and resp.get("credentials"):
            saved[principal] = resp["credentials"]

        p_role = spec["principal_role"]
        c_role = spec["catalog_role"]

        for method, path, payload, ok in (
            ("POST", "/api/management/v1/principal-roles", {"principalRole": {"name": p_role}}, (201, 409)),
            ("POST", f"/api/management/v1/catalogs/{CATALOG}/catalog-roles", {"catalogRole": {"name": c_role}}, (201, 409)),
            ("PUT", f"/api/management/v1/principals/{principal}/principal-roles", {"principalRole": {"name": p_role}}, (200, 201, 409)),
            ("PUT", f"/api/management/v1/principal-roles/{p_role}/catalog-roles/{CATALOG}", {"catalogRole": {"name": c_role}}, (200, 201, 409)),
        ):
            st, resp = http(method, f"{BASE}{path}", payload, auth)
            expect(f"rbac:{principal}:{path.rsplit('/', 1)[-1]}", st, ok, resp)

        for priv in spec["catalog_grants"]:
            st, resp = http(
                "PUT",
                f"{BASE}/api/management/v1/catalogs/{CATALOG}/catalog-roles/{c_role}/grants",
                {"type": "catalog", "privilege": priv},
                auth,
            )
            expect(f"grant:catalog:{c_role}:{priv}", st, (200, 201, 409), resp)

        for ns, privs in spec["namespace_grants"].items():
            for priv in privs:
                st, resp = http(
                    "PUT",
                    f"{BASE}/api/management/v1/catalogs/{CATALOG}/catalog-roles/{c_role}/grants",
                    {"type": "namespace", "namespace": [ns], "privilege": priv},
                    auth,
                )
                expect(f"grant:ns:{ns}:{c_role}:{priv}", st, (200, 201, 409), resp)

    CREDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    CREDS_FILE.write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8")
    os.chmod(CREDS_FILE, 0o644)
    print(f"[polaris-init] Saved principal credentials -> {CREDS_FILE}")
    bi_file = CREDS_FILE.parent / "bi" / CREDS_FILE.name
    bi_file.parent.mkdir(parents=True, exist_ok=True)
    bi_file.write_text(json.dumps({"svc_bi": saved.get("svc_bi")}, indent=2) + "\n", encoding="utf-8")
    os.chmod(bi_file, 0o644)
    print(f"[polaris-init] Saved svc_bi credentials -> {bi_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
