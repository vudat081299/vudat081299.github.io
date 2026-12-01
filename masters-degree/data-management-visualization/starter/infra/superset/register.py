"""Register the read-only lakehouse connection, one panel per BQ and a Data Health dashboard, then prove it is read-only.

    docker compose -f infra/docker-compose.yml run --rm superset-init               # `make run` runs it
    docker compose -f infra/docker-compose.yml run --rm superset-init --check       # checks only
    docker compose -f infra/docker-compose.yml run --rm -T superset-init --export > bi/superset/epl_dashboards.zip
    docker compose -f infra/docker-compose.yml run --rm -T superset-init --import < bi/superset/epl_dashboards.zip
    docker compose -f infra/docker-compose.yml --profile lite run --rm superset-lite-init    # `make run-lite` runs it

Uses Superset's REST API as the admin user from infra/.env. Safe to rerun: finds existing objects by name.
  database   "EPL lakehouse (svc_bi)"   URI duckdb:///:memory:, allow_dml false (superset_config.py attaches
             Polaris as svc_bi, READ_ONLY)
  datasets   one per table in CHARTS (gold.* and ops.*, written by the Dagster assets)
  charts     CHARTS below: seven product panels (one or two per BQ) and four Data Health panels
  dashboards "EPL product: four questions" (/superset/dashboard/epl-product/),
             "EPL data health" (/superset/dashboard/epl-data-health/)
Checks: SELECT on gold returns rows; INSERT is refused; SELECT on bronze is refused (403 from Polaris);
every chart returns data.
Lite (EPL_MODE=lite, `make up-lite`): the database is "EPL local (read-only DuckDB)", URI
duckdb:////opt/starter/data/epl_local.duckdb?access_mode=read_only (the file `make run-lite` writes, mounted
read-only); same datasets, charts and dashboards. The bronze check is printed as SKIP: lite has no Polaris and
no principals, and the file holds bronze and silver too; read-only comes from the file mode and allow_dml false.
"""
from __future__ import annotations

import json
import os
import sys
import time

import requests

BASE = os.environ.get("SUPERSET_URL", "http://superset:8088")
LITE = os.environ.get("EPL_MODE") == "lite"
if LITE:
    DB_NAME = "EPL local (read-only DuckDB)"
    DB_URI = "duckdb:////opt/starter/data/epl_local.duckdb?access_mode=read_only"
else:
    DB_NAME = "EPL lakehouse (svc_bi)"
    DB_URI = "duckdb:///:memory:"
DASHBOARDS = {"product": ("epl-product", "EPL product: four questions"),
              "health": ("epl-data-health", "EPL data health")}


def sql_filter(where: str) -> dict:
    return {"expressionType": "SQL", "sqlExpression": where, "clause": "WHERE"}


def raw_table(columns: list[str], where: str = "", order: tuple[str, bool] | None = None, limit: int = 100,
              search: bool = False):
    """Table chart in raw mode: the rows themselves, no aggregation; `search` adds a search box (e.g. a team)."""
    form = {"viz_type": "table", "query_mode": "raw", "all_columns": columns, "row_limit": limit,
            "adhoc_filters": [sql_filter(where)] if where else [], "include_search": search,
            "order_by_cols": [json.dumps(list(order))] if order else [], "server_pagination": False}
    query = {"columns": columns, "metrics": [], "orderby": [list(order)] if order else [], "row_limit": limit,
             "filters": [], "extras": {"where": where, "having": ""}}
    return form, query


def series(viz: str, x: str, metrics: list[tuple[str, str]], where: str = "", fmt: str = ".3f", limit: int = 100):
    """Line or bar chart: one point per value of x, one series per (SQL expression, label)."""
    m = [{"expressionType": "SQL", "sqlExpression": e, "label": lab} for e, lab in metrics]
    form = {"viz_type": viz, "x_axis": x, "x_axis_sort_asc": True, "metrics": m, "groupby": [], "row_limit": limit,
            "adhoc_filters": [sql_filter(where)] if where else [], "y_axis_format": fmt, "show_legend": len(m) > 1,
            "markerEnabled": True, "show_value": viz.endswith("bar")}
    query = {"columns": [x], "metrics": m, "orderby": [[x, True]], "row_limit": limit, "filters": [],
             "extras": {"where": where, "having": ""}}
    return form, query


# (dashboard, chart name, schema, table, (form data, query)). Titles state what the panel shows; the answer
# sentence and the caveat go in the dashboard text (docs/chart-rules.md of the project).
# A BQ's panels are lines here; a panel added in the Superset UI is dropped from the layout by the next `make run`.
# No referee or manager names on a panel (public repo): BQ-2 panels show counts per era and card type only.
CHARTS = [
    ("product", "BQ-1 flagged matches, variant A (robust z per axis, d²)", "gold", "bq1_outliers_a",
     raw_table(["season_id", "match_date", "home_team", "away_team", "home_goals", "away_goals",
                "z_goals", "z_sot", "z_fouls", "z_cards", "d2", "p_value", "pattern"], "flagged", ("d2", False))),
    ("product", "BQ-2 yellow cards before VAR: observed / expected per referee (ANOM)", "gold", "bq2_referee_anom",
     series("echarts_timeseries_line", "expected",
            [("MAX(ratio)", "O/E"), ("MAX(ldl_adjusted)", "lower limit"), ("MAX(udl_adjusted)", "upper limit")],
            "era = 'pre_var' AND metric = 'yellow'")),
    ("product", "BQ-2 referees outside the limits per era and card type (strict = above, lenient = below)", "gold",
     "bq2_summary",
     raw_table(["era", "metric", "referees_on_chart", "matches_on_chart", "phi", "strict_adjusted", "lenient_adjusted",
                "lenient_detectable"], order=("era", True))),
    ("product", "BQ-3 manager changes within a CUSUM alarm window vs permutation null", "gold", "bq3_summary",
     series("echarts_timeseries_bar", "signal",
            [("MAX(mgr_coincide_share)", "observed share"), ("MAX(mgr_null_mean_share)", "null mean"),
             ("MAX(mgr_null_p95_share)", "null 95th percentile")])),
    ("product", "BQ-3 CUSUM alarms: team, season, alarm date, change point, near a manager change", "gold",
     "bq3_alarms",
     raw_table(["season_id", "team", "signal", "alarm", "alarm_date", "alarm_match_no", "change_match_no",
                "change_date", "near_manager_change", "manager_event_match_no"], order=("alarm_date", False),
               limit=1000, search=True)),
    ("product", "BQ-4 home wins among decisive matches", "gold", "bq4_home_table",
     series("echarts_timeseries_line", "season_id", [("MAX(p_home_given_decisive)", "P(home win | not a draw)")])),
    ("product", "BQ-4 SPRT per season and fanless window: decisive matches to the stopping point, decision", "gold",
     "bq4_sprt_runs",
     raw_table(["run", "kind", "decision", "stop_decisive_no", "stop_match_no", "stop_date", "decisive", "p_hat",
                "binom_p_full"], order=("run", True))),
    ("health", "DQ rule violations (DQ-0xx block, DQ-1xx/2xx flag, DQ-301 quarantine)", "gold", "dq_results",
     series("echarts_timeseries_bar", "rule_id", [("MAX(violations)", "violations")], fmt=",d")),
    ("health", "xG per season (DQ-301): coverage, r with goals and shots on target, usable", "gold", "dq_xg_seasons",
     raw_table(["season_id", "with_xg", "coverage", "r_xg_goals", "r_xg_sot", "plausible", "usable"], "with_xg > 0",
               ("season_id", True))),
    ("health", "Ingest checks: rows in, to bronze, to quarantine", "ops", "ingest_checks",
     raw_table(["checked_at", "source_id", "landing", "rows_in", "rows_bronze", "rows_rejected", "sha256", "run_id"],
               order=("checked_at", False))),
    ("health", "Pipeline runs: one row per asset, latest first", "ops", "pipeline_runs",
     raw_table(["finished_at", "asset", "seconds", "rows_out", "mode", "run_id"], order=("finished_at", False), limit=60)),
]


def say(*a) -> None:
    print(*a, file=sys.stderr if "--export" in sys.argv else sys.stdout, flush=True)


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


def put(s, path: str, body: dict) -> None:
    r = s.put(f"{BASE}{path}", json=body)
    if not r.ok:
        sys.exit(f"PUT {path} -> {r.status_code}: {r.text[:400]}")


def dataset(s, db: int, schema: str, table: str) -> int:
    return find(s, "dataset", "table_name", table) or post(s, "/api/v1/dataset/", {
        "database": db, "schema": schema, "table_name": table})["id"]


def chart(s, ds: int, name: str, form: dict, query: dict) -> int:
    params = {**form, "datasource": f"{ds}__table"}
    qc = {"datasource": {"id": ds, "type": "table"}, "force": False, "form_data": params, "result_format": "json",
          "result_type": "full", "queries": [query]}
    body = {"slice_name": name, "viz_type": form["viz_type"], "datasource_id": ds, "datasource_type": "table",
            "params": json.dumps(params), "query_context": json.dumps(qc)}
    cid = find(s, "chart", "slice_name", name)
    if cid:
        put(s, f"/api/v1/chart/{cid}", body)
        return cid
    return post(s, "/api/v1/chart/", body)["id"]


def rows_of(names: list[str]) -> list[list[int]]:
    """Indexes of the charts on each dashboard row: at most two per row, and a row never mixes two BQs
    (a chart named "BQ-n ..." starts a new row when the previous one belongs to another BQ)."""
    def bq(name: str) -> str | None:
        return name.split(" ", 1)[0] if name.startswith("BQ-") else None
    rows: list[list[int]] = []
    for i, name in enumerate(names):
        if rows and len(rows[-1]) < 2 and bq(names[rows[-1][-1]]) == bq(name):
            rows[-1].append(i)
        else:
            rows.append([i])
    return rows


def layout(title: str, charts: list[tuple[int, str, str]]) -> dict:
    """Dashboard grid from rows_of(): a row of one chart is full width, of two half each. `uuid` in each chart's
    meta lets an export map the layout to its charts; without it an import appends every chart a second time."""
    pos = {"DASHBOARD_VERSION_KEY": "v2", "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
           "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": [], "parents": ["ROOT_ID"]},
           "HEADER_ID": {"type": "HEADER", "id": "HEADER_ID", "meta": {"text": title}}}
    for r, idx in enumerate(rows_of([name for _, name, _ in charts])):
        row = f"ROW-{r}"
        pos["GRID_ID"]["children"].append(row)
        pos[row] = {"type": "ROW", "id": row, "children": [], "parents": ["ROOT_ID", "GRID_ID"],
                    "meta": {"background": "BACKGROUND_TRANSPARENT"}}
        for cid, name, uuid in (charts[i] for i in idx):
            key = f"CHART-{cid}"
            pos[row]["children"].append(key)
            pos[key] = {"type": "CHART", "id": key, "children": [], "parents": ["ROOT_ID", "GRID_ID", row],
                        "meta": {"chartId": cid, "uuid": uuid, "sliceName": name, "width": 12 // len(idx),
                                 "height": 60}}
    return pos


def dashboard(s, key: str, charts: list[tuple[int, str, str]]) -> int:
    slug, title = DASHBOARDS[key]
    body = {"dashboard_title": title, "slug": slug, "published": True,
            "position_json": json.dumps(layout(title, charts)), "json_metadata": json.dumps({"color_scheme": ""})}
    did = find(s, "dashboard", "slug", slug)
    if did:
        put(s, f"/api/v1/dashboard/{did}", body)
    else:
        did = post(s, "/api/v1/dashboard/", body)["id"]
    for cid, *_ in charts:
        put(s, f"/api/v1/chart/{cid}", {"dashboards": [did]})
    return did


def register(s) -> tuple[int, dict[str, int]]:
    db = find(s, "database", "database_name", DB_NAME) or post(s, "/api/v1/database/", {
        "database_name": DB_NAME, "sqlalchemy_uri": DB_URI, "expose_in_sqllab": True,
        "allow_dml": False, "allow_file_upload": False, "allow_run_async": False})["id"]
    ids = {}
    for _, name, schema, table, (form, query) in CHARTS:
        ids[name] = chart(s, dataset(s, db, schema, table), name, form, query)
    listed = s.get(f"{BASE}/api/v1/chart/", params={"q": "(page_size:100,columns:!(id,uuid))"}).json()["result"]
    uuids = {c["id"]: c["uuid"] for c in listed}
    for key in DASHBOARDS:
        did = dashboard(s, key, [(ids[n], n, uuids[ids[n]]) for k, n, *_ in CHARTS if k == key])
        say(f"superset: dashboard '{DASHBOARDS[key][1]}' id {did}, {BASE}/superset/dashboard/{DASHBOARDS[key][0]}/")
    say(f"superset: database id {db} ({DB_URI}, allow_dml false), {len(ids)} charts")
    return db, ids


def sql(s, db: int, query: str) -> tuple[bool, str]:
    r = s.post(f"{BASE}/api/v1/sqllab/execute/", json={"database_id": db, "sql": query, "runAsync": False,
                                                        "schema": "gold", "tab": "smoke", "queryLimit": 1000})
    body = r.json()
    if r.ok and body.get("status") == "success":
        return True, f"{len(body.get('data', []))} rows"
    return False, (body.get("errors") or [{}])[0].get("message", r.text)[:160]


def check(s, db: int, charts: dict[str, int]) -> int:
    fails = 0
    tests = [
        ("SELECT on gold returns rows", "SELECT season_id, p_home_given_decisive FROM gold.bq4_home_table "
                                        "ORDER BY season_id", True),
        ("INSERT is refused (read-only database)", "INSERT INTO gold.bq4_home_table (season_id) VALUES ('x')", False),
        ("bronze is refused (svc_bi has no grant)", "SELECT count(*) FROM lake.bronze.zenodo_matches_raw", False),
    ]
    for name, query, want in tests:
        if LITE and "bronze" in name:
            say(f"SKIP  superset: {name}  -- lite: no Polaris principals; the file is opened read-only")
            continue
        ok, detail = sql(s, db, query)
        good = ok == want
        fails += not good
        say(f"{'PASS' if good else 'FAIL'}  superset: {name}  -- {detail}")
    for name, cid in charts.items():
        r = s.get(f"{BASE}/api/v1/chart/{cid}/data/")
        data = r.json()["result"][0]["data"] if r.ok else []
        fails += not data
        detail = f"{len(data)} rows" if data else f"HTTP {r.status_code} {r.text[:200]}"
        say(f"{'PASS' if data else 'FAIL'}  superset: chart '{name}' has data  -- {detail}")
    return fails


def export(s) -> int:
    ids = [find(s, "dashboard", "slug", slug) for slug, _ in DASHBOARDS.values()]
    if not all(ids):
        say("FAIL  superset: dashboards not registered yet (run `make run` first)")
        return 1
    r = s.get(f"{BASE}/api/v1/dashboard/export/", params={"q": f"!({','.join(map(str, ids))})"})
    r.raise_for_status()
    sys.stdout.buffer.write(r.content)
    say(f"superset: exported {len(ids)} dashboards, {len(r.content)} bytes (ZIP)")
    return 0


def import_zip(s) -> int:
    data = sys.stdin.buffer.read()
    r = s.post(f"{BASE}/api/v1/dashboard/import/", files={"formData": ("epl_dashboards.zip", data, "application/zip")},
               data={"overwrite": "true", "passwords": "{}"})
    say(f"{'PASS' if r.ok else 'FAIL'}  superset: import {len(data)} bytes  -- HTTP {r.status_code} {r.text[:200]}")
    return 0 if r.ok else 1


def main() -> int:
    s = session()
    if "--export" in sys.argv:
        return export(s)
    if "--import" in sys.argv:
        return import_zip(s)
    if "--check" in sys.argv:
        db = find(s, "database", "database_name", DB_NAME)
        charts = {name: find(s, "chart", "slice_name", name) for _, name, *_ in CHARTS}
        if not (db and all(charts.values())):
            say("FAIL  superset: not registered yet (run `make run` first)")
            return 1
    else:
        db, charts = register(s)
    return 1 if check(s, db, charts) else 0


if __name__ == "__main__":
    sys.exit(main())
