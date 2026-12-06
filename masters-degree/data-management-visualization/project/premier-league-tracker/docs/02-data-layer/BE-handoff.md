# 🤝 BE handoff · 02 Data Layer → 03 Architecture

Status of the data requirements for BE (`03`), data layer v0.6.0. The data role implemented the data requirements in the team code; BE owns what is left below. Owner: `02-data-layer`.

- One requirement list: `REQ-01`..`REQ-19` in [`data-model.md` → Required changes](data-model.md#-required-changes); each row there carries its status.
- Done = the listed `AC-xx` in [`acceptance-checks.md`](acceptance-checks.md) is `pass` and the listed `DQ-xxx` rules give their `expected_violations` in [`dq-rules.yaml`](../../contracts/dq-rules.yaml).
- Verified on real `DS-01` and `DS-08` data with profile `local_test` and on the Docker stack (`dev`, Polaris/Iceberg, `DL-07` reading `ops.*` as `svc_bi`): [`acceptance-checks.md` → Build under test](acceptance-checks.md#-build-under-test).

## ✅ Done

| REQ | What | Where |
|---|---|---|
| `REQ-03` | `DS-08` at the pinned revisions → `bronze.wiki_manager_changes`; User-Agent from `WIKI_USER_AGENT` | `pipelines/ingestion/ingest_wiki_managers.py`, `fetch_data.py` (pages by `oldid`), `run_all.py`, Dagster asset `bronze_wiki_manager_changes`; `tests/ingestion/test_wiki_managers.py` |
| `REQ-04`, `REQ-14` | Tenures from `DS-08`; `_source_row_num` on `fact_match`; `start_ds08_*` on `dim_manager_tenure` | `dbt/models/staging/stg_wiki_manager_changes.sql`, `dbt/models/silver/int_team_match_base.sql`, `int_team_match_tenure.sql`, `dim_manager.sql`, `dim_manager_tenure.sql`, `fact_match.sql`, `fact_team_match.sql`; `DQ-018` |
| `REQ-05` | `is_caretaker`, `tenure_start_source`, `start_ds08_revision_id` on `gold.bq3_team_cusum` | `pipelines/analytics/bq3_cusum.py`; `contracts/serving.yaml` |
| `REQ-07` | `crowd_regime` from dated windows; `is_closed_doors` from it; also served on BQ-4 | `fact_match.sql` (`CASE` on match date), `bq4_home_advantage_sprt.sql`; `DQ-026` |
| `REQ-08` | `team_match_no` | `fact_team_match.sql` |
| `REQ-01`, `REQ-02` | BQ-1 without xG; goals, shots on target, cards, fouls (`z_fouls`), every statistic within `season_id` | `dbt/models/gold/bq1_match_outliers.sql`; `DQ-016`, `DQ-027` |
| `REQ-13` | `gold.dataset_meta` one row per `gold.bq1`..`bq4`; caveats `DQI-007`, `DQI-008`, `DQI-013` | `dataset_meta.sql`; bq3 row from `bq3_cusum.py` |
| `REQ-11` | Every kept rule runs with its id (`meta.dq_id`); `DQ-011` is the pytest marked `dq_id("DQ-011")`, run by `make test-analytics`, not in the WAP gate | `dbt/models/*/schema.yml`, `dbt/tests/`, `tests/analytics/test_bq3_cusum.py`; map in `dq-rules.yaml` `implemented_by` |
| `REQ-16`, `REQ-17` | `ops.dq_results` one row per DQ id with `rows_checked`, `rows_failed`; `ops.pipeline_runs` per table and per stage, `failed` rows | `pipelines/common/telemetry.py`, `pipelines/transform/run_dbt.py`, `run_all.py`; `tests/transform/test_dbt_telemetry.py`; [`telemetry-spec.md`](telemetry-spec.md) |
| `DL-07` | Data Health dashboard bundle, loaded at Superset start | `bi/superset/ops/`, `infra/superset/init_superset.sh`, `superset_config.py` |

## 🧰 Left for BE

1. Findings of the latest acceptance run: [`acceptance-checks.md`](acceptance-checks.md) → Findings for 03.
2. Advisory, no BQ effect, skip if short of time: `REQ-06`, `REQ-09`, `REQ-10`, `REQ-12`, `REQ-18`, `REQ-19` (the `DL-07` container chart waits on `REQ-19`).

## ▶️ How to run

```bash
make up                  # rebuilds the image (new beautifulsoup4, lxml, pandas) and starts the stack
make fetch-data          # host, internet: DS-01..DS-06 and DS-08 pinned pages into data/raw/; needs WIKI_USER_AGENT (.env)
make ingest-bronze       # DS-01..DS-06, DS-08 → bronze.*
make transform           # dbt run → bq3 → dbt test (WAP gate) → promote gold.*; writes ops.* (adds the new ops.dq_results columns)
make test-ingestion test-transform test-analytics   # DQ-011 runs in test-analytics
```

## ❓ Open questions that change BE work

The build uses the default until the owner answers.

| Q | Owner | Default for the build | If the answer differs |
|---|---|---|---|
| `Q-03` | 01 | `limited` matches are their own group, excluded from the BQ-4 fanless test | BQ-4 drops them; `crowd_regime` stays |
| `Q-04` | 01 | BQ-1 axes goals, shots on target, cards, fouls | Axis list in `REQ-02` changes |
| `Q-07` | 04 | Dashboard shows names as `serving.yaml` serves them today | Serve ids only |
| `Q-08` | 01 | `DS-08` accepted as a second source | Drop the manager overlay (`REQ-03`..`REQ-05`); team CUSUM runs unchanged |

Questions about a REQ, a count, or a rule: ask `02-data-layer`; do not change the spec in your PR.
