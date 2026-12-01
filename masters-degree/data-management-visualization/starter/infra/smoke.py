"""`make smoke`: is the stack up, and does Polaris enforce least privilege?

    docker compose -f infra/docker-compose.yml run --rm tools python infra/smoke.py

Checks, each PASS or FAIL, exit 1 on any FAIL:
  1. every service answers its health endpoint (postgres, minio, polaris, dagster, superset)
  2. svc_ingest can create and append to a bronze table
  3. svc_bi is denied READ on bronze
  4. svc_bi is denied WRITE everywhere (create in each namespace, insert into a gold table)
  5. svc_transform is denied WRITE on bronze (read-only S3 credentials)
  6. DuckDB reads an Iceberg table through Polaris as svc_bi (gold.smoke_canary)
  7. svc_bi is denied Iceberg maintenance (expire snapshots of gold.smoke_canary); svc_transform runs it after
     every `make run` (asset iceberg_maintenance)
Cleanup: gold.smoke_canary is dropped at the end. bronze.smoke_canary stays and gets one row per run: no service
principal may drop a bronze table (append-only), and the smoke test never holds the root credentials.
"""
from __future__ import annotations

import socket
import sys
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, "/opt/starter")
from orchestration.lakehouse import connect  # noqa: E402

NAMESPACES = ["bronze", "silver", "gold_staging", "gold", "quarantine", "ops"]
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  -- ' + detail if detail else ''}", flush=True)


def http_ok(url: str) -> tuple[bool, str]:
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return r.status == 200, f"HTTP {r.status}"
    except Exception as e:                       # noqa: BLE001
        return False, str(e)[:120]


def denied(con, sql: str) -> tuple[bool, str]:
    """True when the statement fails with an authorization error (Polaris 403 or S3 AccessDenied)."""
    try:
        con.execute(sql).fetchall()              # fetch: a table function commits only once its result is read
        return False, "statement succeeded"
    except Exception as e:                       # noqa: BLE001
        msg = str(e)
        hit = any(k in msg for k in ("403", "Forbidden", "not authorized", "AccessDenied", "Access Denied"))
        return hit, msg.splitlines()[0][:140]


def main() -> int:
    # 1. health
    try:
        socket.create_connection(("postgres", 5432), timeout=5).close()
        check("postgres accepts connections", True, "postgres:5432")
    except OSError as e:
        check("postgres accepts connections", False, str(e))
    for name, url in [("minio", "http://minio:9000/minio/health/live"),
                      ("polaris", "http://polaris:8182/q/health/ready"),
                      ("dagster", "http://dagster:3000/server_info"),
                      ("superset", "http://superset:8088/health")]:
        check(f"{name} healthy", *http_ok(url))

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    ingest, transform, bi = connect("svc_ingest"), connect("svc_transform"), connect("svc_bi")

    # 2. svc_ingest writes bronze
    try:
        ingest.execute("CREATE TABLE IF NOT EXISTS lake.bronze.smoke_canary (checked_at TIMESTAMP, note VARCHAR)")
        before = ingest.execute("SELECT count(*) FROM lake.bronze.smoke_canary").fetchone()[0]
        ingest.execute("INSERT INTO lake.bronze.smoke_canary VALUES (?, 'svc_ingest')", [now])
        after = ingest.execute("SELECT count(*) FROM lake.bronze.smoke_canary").fetchone()[0]
        check("svc_ingest can write bronze", after == before + 1, f"bronze.smoke_canary {before} -> {after} rows")
    except Exception as e:                       # noqa: BLE001
        check("svc_ingest can write bronze", False, str(e)[:160])

    # 3. svc_bi cannot read bronze
    check("svc_bi denied READ on bronze", *denied(bi, "SELECT count(*) FROM lake.bronze.smoke_canary"))

    # 6 (setup). svc_transform publishes a gold canary for svc_bi to read
    transform.execute("CREATE TABLE IF NOT EXISTS lake.gold.smoke_canary (checked_at TIMESTAMP, note VARCHAR)")
    transform.execute("INSERT INTO lake.gold.smoke_canary VALUES (?, 'svc_transform')", [now])
    transform.execute("INSERT INTO lake.gold.smoke_canary VALUES (?, 'svc_transform')", [now])   # 2 snapshots for 7.

    # 4. svc_bi cannot write anywhere
    for ns in NAMESPACES:
        check(f"svc_bi denied CREATE in {ns}", *denied(bi, f"CREATE TABLE lake.{ns}.smoke_bi (x INTEGER)"))
    check("svc_bi denied INSERT into gold", *denied(bi, "INSERT INTO lake.gold.smoke_canary VALUES (now(), 'bi')"))

    # 5. svc_transform reads bronze but cannot write it
    check("svc_transform denied WRITE on bronze",
          *denied(transform, "INSERT INTO lake.bronze.smoke_canary VALUES (now(), 'transform')"))

    # 6. DuckDB reads Iceberg through Polaris as svc_bi
    try:
        n = bi.execute("SELECT count(*) FROM lake.gold.smoke_canary").fetchone()[0]
        check("DuckDB reads Iceberg gold.smoke_canary as svc_bi", n > 0, f"{n} rows")
    except Exception as e:                       # noqa: BLE001
        check("DuckDB reads Iceberg gold.smoke_canary as svc_bi", False, str(e)[:160])

    # 7. maintenance (it rewrites table metadata) is a write: svc_bi gets 403 from Polaris
    check("svc_bi denied Iceberg maintenance on gold",
          *denied(bi, "SELECT * FROM iceberg_expire_snapshots('lake.gold.smoke_canary', "
                      "older_than := now()::TIMESTAMP, retain_last := 1)"))

    try:                                         # cleanup, not a check: svc_transform owns gold
        transform.execute("DROP TABLE IF EXISTS lake.gold.smoke_canary")
    except Exception as e:                       # noqa: BLE001
        print(f"note: could not drop gold.smoke_canary ({str(e)[:80]})")

    bad = [r for r in results if not r[1]]
    print(f"\nsmoke: {len(results) - len(bad)}/{len(results)} PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
