# 📊 Product Dashboards (Apache Superset · `gold.*`)

Version-controlled Apache Superset YAML bundles for the four EPL analytical Business Questions (`BQ-1`..`BQ-4`), auto-imported on container startup by `infra/superset/init_superset.sh`.

## 🗂️ Bundles

| Bundle | Dashboard URL | Gold Views (`svc_bi`) | Status |
|---|---|---|---|
| `bq1_match_outliers/` | `http://127.0.0.1:${SUPERSET_PORT:-8088}/superset/dashboard/bq1-match-outliers/` | `gold.bq1_match_outliers`, `gold.dataset_meta` | active |
| `bq2_referee_anom/` | — | `gold.bq2_referee_anom`, `gold.dataset_meta` | planned |
| `bq3_team_cusum/` | — | `gold.bq3_team_cusum`, `gold.dataset_meta` | planned |
| `bq4_home_advantage_sprt/` | — | `gold.bq4_home_advantage_sprt`, `gold.dataset_meta` | planned |

## 🔒 Serving Isolation
- Every bundle shares the read-only `EPL Lakehouse (svc_bi)` DuckDB connection (`uuid: 39b913e8-f9c7-486b-9aed-f64624a25f00`).
- `infra/superset/superset_config.py` attaches Polaris as `svc_bi` (read grants on `gold.*` and `ops.*` only; `bronze.*` and `silver.*` denied) and locks DuckDB external access.
- Every page displays freshness (`last_updated_ts`), coverage (`seasons_covered`), and `active_caveats` from `gold.dataset_meta`.

## 🔄 Updating a Bundle
1. Edit charts/layout in the Superset UI or YAML directly.
2. Restart `superset` (`docker compose --env-file .env -f infra/docker-compose.yml restart superset`); `init_superset.sh` overwrites datasets, charts, and dashboards from Git.
3. Run `make test-bi` to verify YAML integrity, serving SQL, and `svc_bi` RBAC.
