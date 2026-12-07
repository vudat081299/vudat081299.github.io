# Data freeze

The numbers in `report/report.md`, the slides and the dashboards come from this run. Do not rerun before the
submission; if `promote_gold` failed midway, run `make run` again and record the new ids here.

## Freeze

| Item | Value |
|---|---|
| Freeze date | 2026-12-01 |
| Stack run (Dagster `run_id`, last `make run`) | `a4a0abc5-4d13-4132-8a90-7733cf98e8ac` |
| Same numbers without the stack (`run_local`, `results/run_meta.json`) | `ab5abefa8b21`; `make parity` 21/21 tables equal |
| After the BQ-4 deviation of 2026-12-07 (`docs/analysis-plan.md`) | `run_local` `e36910db1bd8`: only the `bq4_sprt_runs` stop points differ; rerun `make run` and record the new stack id |
| DS-01 | Zenodo 22055597 v1.1.0, `EPL_Match_Data_2000_2026.csv`, SHA-256 `ad2fd638047e4c7fe4a46ff19e9ac8d841096acbb6d7e412336fec30996b79b3` |
| DS-02 | 26 Wikipedia revisions, below |
| Bronze snapshot `bronze.zenodo_matches_raw` | `3290967938713076865` |
| Bronze snapshot `bronze.wiki_manager_changes` / `wiki_manager_coverage` | `4958351722375760024` / `7838810536706916851` |
| Plan | `docs/analysis-plan.md`, tag `plan-locked` in your own repo |
| Images and packages | `infra/README.md` (versions table), `results/run_meta.json` (Python packages) |

Read the ids again (stack running):

    docker compose -f infra/docker-compose.yml exec dagster python -c "from orchestration.lakehouse import store; s = store(); [print(t, s.snapshot_id('gold', t)) for t in s.tables('gold')]"

## Wikipedia revisions (DS-02)

| Season | Revision | Season | Revision | Season | Revision |
|---|---|---|---|---|---|
| 2000-01 | 1371813087 | 2009-10 | 1378398479 | 2018-19 | 1388134856 |
| 2001-02 | 1377477843 | 2010-11 | 1386946937 | 2019-20 | 1386500947 |
| 2002-03 | 1384505570 | 2011-12 | 1386951607 | 2020-21 | 1388358177 |
| 2003-04 | 1377475949 | 2012-13 | 1388014945 | 2021-22 | 1383732454 |
| 2004-05 | 1377460135 | 2013-14 | 1388327983 | 2022-23 | 1376677138 |
| 2005-06 | 1379044704 | 2014-15 | 1386681979 | 2023-24 | 1385234693 |
| 2006-07 | 1386821162 | 2015-16 | 1389066107 | 2024-25 | 1385234983 |
| 2007-08 | 1384509247 | 2016-17 | 1386694186 | 2025-26 | 1387837949 |
| 2008-09 | 1386715734 | 2017-18 | 1378397285 | | |

## Gold snapshots (run `a4a0abc5-…`)

| Table | Snapshot | Table | Snapshot |
|---|---|---|---|
| bq1_match_totals | 1558512868692149360 | bq3_summary | 2562747957189496072 |
| bq1_outliers_a | 1003042226720817386 | bq3_team_signal | 5171914512895918512 |
| bq1_outliers_b | none (empty: DQ-301) | bq4_home_table | 7399139731548489276 |
| bq1_summary | 1104034219094134540 | bq4_oc_asn | 3755862225074015513 |
| bq2_referee_anom | 1014488157200338165 | bq4_season_results | 6374194325270515048 |
| bq2_referee_cards | 4964660630142273280 | bq4_sprt_runs | 7987212642114489785 |
| bq2_summary | 1846010282910633030 | bq4_summary | 349943368123500125 |
| bq3_alarms | 2764596633707431743 | dq_manager_crosscheck | 1665159005382460804 |
| bq3_cusum_path | 4111233396003850558 | dq_results | 8802355187296258941 |
| bq3_manager_vs_change | 3272230067232392115 | dq_rows | 6319077208978114271 |
| | | dq_xg_seasons | 5875044129958022611 |

`gold.match_live` (Phase 2 stream, snapshot 8545066990115003204) is not part of the frozen batch results.

## Verified on this freeze

From a clean state (`make clean`): `make up` 5 services healthy · `make smoke` 17/17 PASS · `make run` RUN_SUCCESS,
dbt `PASS=47 WARN=8 ERROR=0`, 14 `PASS  superset` lines · `make parity` 21/21 · `make test` 123 passed, dbt
`PASS=49 WARN=6 ERROR=0` · streaming: `make smoke-stream` kafka 3/3, lakehouse 22/22 after the first and the second
replay of 2020-21 · `make down-stream` then `make run` again: same numbers.
