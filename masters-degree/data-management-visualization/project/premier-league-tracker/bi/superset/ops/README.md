# DL-07 · Data Health dashboard (Superset)

`data_health/` is a Superset import bundle (YAML: database, datasets, charts, dashboard) for the Data Health dashboard specified in [`telemetry-spec.md`](../../../docs/02-data-layer/telemetry-spec.md#-what-dl-07-needs-from-ops).

Why a YAML bundle: it is Superset's own export format, so it diffs in Git, round-trips through the UI export, and loads at start without a running API.

## Load
- `infra/superset/init_superset.sh` imports every `bi/superset/<area>/<bundle>/metadata.yaml` bundle on each container start (mounted at `/app/bi_exports`).
- Datasets, charts and the dashboard are overwritten from Git on every start. The database entry is created once and then left as is.
- Open: `http://127.0.0.1:${SUPERSET_PORT}/superset/dashboard/data-health/`.

## Connection
- Database `EPL Lakehouse (svc_bi)` is `duckdb:///:memory:`.
- `infra/superset/superset_config.py` attaches Polaris to every in-memory DuckDB connection as `svc_bi` (`ATTACH ... AS lake`, `USE lake.ops`), so datasets read `ops.<table>` and nothing outside the `svc_bi` grants.
- The hook then sets `enable_external_access = false` (Polaris and the warehouse bucket allowed) and locks the configuration: SQL cannot read local files or the environment.
- Superset mounts `infra/.runtime/bi/` (svc_bi credentials only); the database has `expose_in_sqllab: false`.

## Charts
| Chart | Answers | Dataset |
|---|---|---|
| Gold freshness (minutes) | H-6 | `ops.pipeline_runs` (`layer = 'gold'`, `status = 'success'`) |
| DQ result per rule (latest run) | H-3, H-4 | `dq_results_latest_run` (SQL over `ops.dq_results`, newest `run_id`) |
| Row flow bronze > silver > gold (latest run) | H-1, H-2 | `pipeline_runs_latest_run` (SQL over `ops.pipeline_runs`, newest non-`ops` `run_id`) |
| WAP gate and run failure history | H-5, H-7 | `ops.dq_results` (`check_id` in `WAP_GATE`, `RUN_FAILURE`) |
| Rejected rows per run date | H-3 | `ops.pipeline_runs` |
| Run log (latest first) | H-7 | `ops.pipeline_runs` |

Container usage (H-8, `ops.system_metrics`) is not built: it waits for REQ-19.
"Latest run" is one `run_id`. Row flow shows Bronze only when Bronze and transform share it (Dagster `season_refresh_job`); `make ingest-bronze` then `make transform` write separate run ids, so the latest run is transform only. A Dagster re-run on loaded Bronze shows each bronze row as `skipped_already_loaded` with `records_out` `0`.

## Change the dashboard
1. Edit in the Superset UI, then Dashboards → Export.
2. Replace `data_health/` with the unzipped bundle folder (keep the folder name), and review the diff.
3. Restart the `superset` service; the loader re-imports it.
