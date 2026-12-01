"""Polaris bootstrap: catalog on MinIO, six namespaces, three service principals with least privilege.

    docker compose run --rm polaris-init          # `make up` runs it; safe to rerun
    python infra/polaris/bootstrap.py --stream    # service stream-init (`make up-stream`): only the Phase 2 part below

Runs as the root principal (created by polaris-bootstrap). Writes each service principal's client id and
secret to $POLARIS_CREDENTIALS_DIR/<principal>/credentials.json (a docker volume; Superset mounts only
svc_bi/). A principal that already exists keeps its credentials; if its file is missing they are rotated.

Who may do what (privileges granted on a namespace apply to every table in it):
    svc_ingest     write bronze, quarantine, ops                     (append raw data, rejected rows, run logs)
    svc_transform  read bronze; write silver, gold_staging, gold, quarantine, ops
    svc_bi         read gold, ops                                     (nothing else, never write)

--stream (Phase 2, profile streaming) adds, after the above exists:
    tables bronze.match_events and gold.match_live (schemas in pipelines/streaming/events.py), created here as root;
    svc_stream     read + write data of those two tables only: table grants, no namespace grant, so it cannot list,
                   create or drop any table, nor read anything else (`make smoke-stream` checks it)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import requests

BASE = os.environ.get("POLARIS_BASE", "http://polaris:8181")
CATALOG = os.environ.get("POLARIS_CATALOG", "epl_lakehouse")
BUCKET = os.environ.get("WAREHOUSE_BUCKET", "epl-warehouse")
S3_ENDPOINT = os.environ.get("S3_ENDPOINT", "http://minio:9000")
CRED_DIR = Path(os.environ.get("POLARIS_CREDENTIALS_DIR", "/run/epl"))

NAMESPACES = ["bronze", "silver", "gold_staging", "gold", "quarantine", "ops"]
READ = ["NAMESPACE_READ_PROPERTIES", "TABLE_LIST", "TABLE_READ_PROPERTIES", "TABLE_READ_DATA"]
WRITE = READ + ["TABLE_CREATE", "TABLE_WRITE_PROPERTIES", "TABLE_WRITE_DATA", "TABLE_DROP"]
APPEND = READ + ["TABLE_CREATE", "TABLE_WRITE_DATA"]          # bronze is append-only: no TABLE_DROP

# Phase 2: table grants, not namespace grants. TABLE_WRITE_PROPERTIES lets the job expire old snapshots of the table.
STREAM = ["TABLE_READ_PROPERTIES", "TABLE_READ_DATA", "TABLE_WRITE_DATA", "TABLE_WRITE_PROPERTIES"]

# principal -> {catalog role: (namespaces, privileges)}; a (namespace, table) pair instead of a namespace = table grant
ACCESS = {
    "svc_ingest": {"ingest_writer": (["bronze", "quarantine", "ops"], APPEND)},
    "svc_transform": {"transform_reader": (["bronze"], READ),
                      "transform_writer": (["silver", "gold_staging", "gold", "quarantine", "ops"], WRITE)},
    "svc_bi": {"bi_reader": (["gold", "ops"], READ)},
}


class Polaris:
    def __init__(self, client_id: str, secret: str):
        r = requests.post(f"{BASE}/api/catalog/v1/oauth/tokens", timeout=30,
                          data={"grant_type": "client_credentials", "client_id": client_id,
                                "client_secret": secret, "scope": "PRINCIPAL_ROLE:ALL"})
        r.raise_for_status()
        self.s = requests.Session()
        self.s.headers["Authorization"] = f"Bearer {r.json()['access_token']}"

    def call(self, method: str, path: str, body: dict | None = None, ok_exists: bool = True) -> dict:
        r = self.s.request(method, f"{BASE}{path}", json=body, timeout=30)
        if r.status_code == 409 and ok_exists:
            return {"exists": True}
        if r.status_code >= 400:
            sys.exit(f"{method} {path} -> {r.status_code}: {r.text[:500]}")
        return r.json() if r.content else {}


def create_catalog(p: Polaris) -> None:
    base = f"s3://{BUCKET}/warehouse"
    p.call("POST", "/api/management/v1/catalogs", {"catalog": {
        "name": CATALOG, "type": "INTERNAL",
        "properties": {"default-base-location": base},
        "storageConfigInfo": {
            "storageType": "S3", "allowedLocations": [base],
            # MinIO ignores the role ARN of AssumeRole; Polaris needs one to ask for scoped credentials.
            "roleArn": "arn:aws:iam::000000000000:role/epl-polaris",
            "region": "us-east-1", "endpoint": S3_ENDPOINT, "stsEndpoint": S3_ENDPOINT,
            # MinIO rejects a session policy that names a KMS key ARN (README, lỗi 4).
            "pathStyleAccess": True, "kmsUnavailable": True}}})
    # Rerun after a config change: the catalog exists, so update its storage config in place.
    cur = p.call("GET", f"/api/management/v1/catalogs/{CATALOG}")
    want = {**cur["storageConfigInfo"], "kmsUnavailable": True, "pathStyleAccess": True}
    if want != cur["storageConfigInfo"]:
        p.call("PUT", f"/api/management/v1/catalogs/{CATALOG}",
               {"currentEntityVersion": cur["entityVersion"], "storageConfigInfo": want})
    for ns in NAMESPACES:
        p.call("POST", f"/api/catalog/v1/{CATALOG}/namespaces", {"namespace": [ns]})


def save(principal: str, creds: dict) -> None:
    d = CRED_DIR / principal
    d.mkdir(parents=True, exist_ok=True)
    f = d / "credentials.json"
    f.write_text(json.dumps({"principal": principal, "client_id": creds["clientId"],
                             "client_secret": creds["clientSecret"]}))
    f.chmod(0o644)       # the Superset container runs as another uid; the volume is not on the host


def create_principal(p: Polaris, name: str, roles: dict) -> None:
    mgmt = "/api/management/v1"
    r = p.call("POST", f"{mgmt}/principals", {"principal": {"name": name}})
    if "credentials" in r:
        save(name, r["credentials"])
    elif not (CRED_DIR / name / "credentials.json").exists():
        save(name, p.call("POST", f"{mgmt}/principals/{name}/rotate")["credentials"])
    prole = f"{name}_role"
    p.call("POST", f"{mgmt}/principal-roles", {"principalRole": {"name": prole}})
    p.call("PUT", f"{mgmt}/principals/{name}/principal-roles", {"principalRole": {"name": prole}})
    for crole, (namespaces, privileges) in roles.items():
        p.call("POST", f"{mgmt}/catalogs/{CATALOG}/catalog-roles", {"catalogRole": {"name": crole}})
        for ns in namespaces:
            for priv in privileges:
                grant = ({"type": "table", "namespace": [ns[0]], "tableName": ns[1]} if isinstance(ns, tuple)
                         else {"type": "namespace", "namespace": [ns]})
                p.call("PUT", f"{mgmt}/catalogs/{CATALOG}/catalog-roles/{crole}/grants",
                       {"grant": {**grant, "privilege": priv}})
        p.call("PUT", f"{mgmt}/principal-roles/{prole}/catalog-roles/{CATALOG}", {"catalogRole": {"name": crole}})


def create_stream_tables(p: Polaris) -> list[tuple[str, str]]:
    """bronze.match_events (identity partition on season_id) and gold.match_live, empty, Iceberg v2. An existing table
    is left as it is (409): after a schema change in events.py, drop it as root or `make clean`."""
    from pipelines.streaming import events as ev
    out = []
    for (ns, name), cols, part in ((ev.BRONZE_TABLE, ev.BRONZE_COLUMNS, ev.BRONZE_PARTITION),
                                   (ev.GOLD_TABLE, ev.GOLD_COLUMNS, None)):
        fields = [{"id": i, "name": c, "required": False, "type": t} for i, (c, t) in enumerate(cols, 1)]
        body = {"name": name, "schema": {"type": "struct", "schema-id": 0, "fields": fields},
                # each micro-batch commits: keep only the last 20 metadata files
                "properties": {"format-version": "2", "write.metadata.delete-after-commit.enabled": "true",
                               "write.metadata.previous-versions-max": "20"}}
        if part:
            body["partition-spec"] = {"spec-id": 0, "fields": [{"source-id": [c for c, _ in cols].index(part) + 1,
                                                                 "field-id": 1000, "name": part,
                                                                 "transform": "identity"}]}
        p.call("POST", f"/api/catalog/v1/{CATALOG}/namespaces/{ns}/tables", body)
        out.append((ns, name))
    return out


def main(argv: list[str] | None = None) -> int:
    root = Polaris(os.environ["POLARIS_ROOT_CLIENT_ID"], os.environ["POLARIS_ROOT_CLIENT_SECRET"])
    if "--stream" in (sys.argv[1:] if argv is None else argv):
        tables = create_stream_tables(root)
        create_principal(root, "svc_stream", {"stream_writer": (tables, STREAM)})
        print(f"stream-init: tables {['.'.join(t) for t in tables]}, principal svc_stream: {STREAM} on those only")
        return 0
    create_catalog(root)
    for name, roles in ACCESS.items():
        create_principal(root, name, roles)
    grants = {n: sorted({ns for _, (nss, _) in r.items() for ns in nss}) for n, r in ACCESS.items()}
    print(f"polaris-init: catalog {CATALOG}, namespaces {NAMESPACES}, principals {grants}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
