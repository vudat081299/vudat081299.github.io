"""Register the read-only lakehouse connection + one BQ-4 chart in Superset, then prove it is read-only.

    docker compose -f infra/docker-compose.yml run --rm superset-init           # `make up` runs it
    docker compose -f infra/docker-compose.yml run --rm superset-init --check   # checks only (`make smoke`)

Uses Superset's REST API as the admin user from infra/.env. Safe to rerun: finds existing objects by name.
  database  "EPL lakehouse (svc_bi)"   URI duckdb:///:memory:, allow_dml false (superset_config.py attaches
            Polaris as svc_bi, READ_ONLY)
  dataset   gold.bq4_home_table        (written by asset gold_bq4, published by promote_gold)
  chart     "BQ-4 home wins among decisive matches"
Checks: SELECT on gold returns rows; INSERT is refused; SELECT on bronze is refused (403 from Polaris).
"""
from __future__ import annotations

import json
import os
import sys
import time

import requests

BASE = os.environ.get("SUPERSET_URL", "http://superset:8088")
DB_NAME = "EPL lakehouse (svc_bi)"
DB_URI = "duckdb:///:memory:"
CHART = "BQ-4 home wins among decisive matches"


def session() -> requests.Session:
    s = requests.Session()
    for _ in range(60):
        try:
            if s.get(f"{BASE}/health", timeout=5).ok:
                break
        except requests.RequestException:
            pass
        time.sleep(5)
    r = s.post(f"{BASE}/api/v1/security/login", json={"username": os.environ["SUPERSET_ADMIN_USER"],
               "password": os.environ["SUPERSET_ADMIN_PASSWORD"], "provider": "db", "refresh": True})
    r.raise_for_status()
    s.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    s.headers["X-CSRFToken"] = s.get(f"{BASE}/api/v1/security/csrf_token/").json()["result"]
    s.headers["Referer"] = BASE
    return s


def find(s, kind: str, col: str, value: str) -> int | None:
    q = f"(filters:!((col:{col},opr:eq,value:'{value}')))"
    res = s.get(f"{BASE}/api/v1/{kind}/", params={"q": q}).json().get("result", [])
    return res[0]["id"] if res else None


def post(s, path: str, body: dict) -> dict:
    r = s.post(f"{BASE}{path}", json=body)
    if not r.ok:
        sys.exit(f"POST {path} -> {r.status_code}: {r.text[:400]}")
    return r.json()


def register(s) -> tuple[int, int]:
    db = find(s, "database", "database_name", DB_NAME) or post(s, "/api/v1/database/", {
        "database_name": DB_NAME, "sqlalchemy_uri": DB_URI, "expose_in_sqllab": True,
        "allow_dml": False, "allow_file_upload": False, "allow_run_async": False})["id"]
    ds = find(s, "dataset", "table_name", "bq4_home_table") or post(s, "/api/v1/dataset/", {
        "database": db, "schema": "gold", "table_name": "bq4_home_table"})["id"]
    params = chart_params(ds)
    body = {"slice_name": CHART, "viz_type": params["viz_type"], "datasource_id": ds, "datasource_type": "table",
            "params": json.dumps(params), "query_context": json.dumps(query_context(ds, params)),
            "description": "Share of home wins among decisive matches per season (gold.bq4_home_table). "
                           "The 2020-21 dip is the closed-doors season."}
    chart = find(s, "chart", "slice_name", CHART)
    if chart:
        s.put(f"{BASE}/api/v1/chart/{chart}", json=body).raise_for_status()
    else:
        chart = post(s, "/api/v1/chart/", body)["id"]
    print(f"superset: database id {db} ({DB_URI}, allow_dml false), dataset gold.bq4_home_table id {ds}, "
          f"chart '{CHART}' id {chart}")
    return db, chart


METRIC = {"expressionType": "SQL", "sqlExpression": "MAX(p_home_given_decisive)", "label": "P(home win | not a draw)"}


def chart_params(ds: int) -> dict:
    return {"datasource": f"{ds}__table", "viz_type": "echarts_timeseries_line", "x_axis": "season_id",
            "x_axis_sort_asc": True, "metrics": [METRIC], "groupby": [], "adhoc_filters": [], "row_limit": 100,
            "y_axis_format": ".3f", "show_legend": False, "markerEnabled": True}


def query_context(ds: int, params: dict) -> dict:
    """What the chart asks the database: one point per season, in season order."""
    return {"datasource": {"id": ds, "type": "table"}, "force": False, "form_data": params,
            "result_format": "json", "result_type": "full",
            "queries": [{"columns": ["season_id"], "metrics": [METRIC], "orderby": [["season_id", True]],
                         "row_limit": 100, "filters": []}]}


def sql(s, db: int, query: str) -> tuple[bool, str]:
    r = s.post(f"{BASE}/api/v1/sqllab/execute/", json={"database_id": db, "sql": query, "runAsync": False,
                                                        "schema": "gold", "tab": "smoke", "queryLimit": 1000})
    body = r.json()
    if r.ok and body.get("status") == "success":
        return True, f"{len(body.get('data', []))} rows"
    return False, (body.get("errors") or [{}])[0].get("message", r.text)[:160]


def check(s, db: int, chart: int) -> int:
    fails = 0
    tests = [
        ("SELECT on gold returns rows", "SELECT season_id, p_home_given_decisive FROM gold.bq4_home_table "
                                        "ORDER BY season_id", True),
        ("INSERT is refused (read-only database)", "INSERT INTO gold.bq4_home_table (season_id) VALUES ('x')", False),
        ("bronze is refused (svc_bi has no grant)", "SELECT count(*) FROM lake.bronze.zenodo_matches_raw", False),
    ]
    for name, query, want in tests:
        ok, detail = sql(s, db, query)
        good = ok == want
        fails += not good
        print(f"{'PASS' if good else 'FAIL'}  superset: {name}  -- {detail}")
    r = s.get(f"{BASE}/api/v1/chart/{chart}/data/")
    data = r.json()["result"][0]["data"] if r.ok else []
    fails += not data
    detail = f"{len(data)} points, first {data[0]}" if data else f"HTTP {r.status_code} {r.text[:200]}"
    print(f"{'PASS' if data else 'FAIL'}  superset: chart '{CHART}' has data  -- {detail}")
    return fails


def main() -> int:
    s = session()
    if "--check" in sys.argv:
        db, chart = find(s, "database", "database_name", DB_NAME), find(s, "chart", "slice_name", CHART)
        if not (db and chart):
            print("FAIL  superset: not registered yet (run `make up` again)")
            return 1
    else:
        db, chart = register(s)
    return 1 if check(s, db, chart) else 0


if __name__ == "__main__":
    sys.exit(main())
