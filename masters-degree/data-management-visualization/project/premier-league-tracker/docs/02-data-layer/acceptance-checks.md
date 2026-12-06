# ✅ DL-09 · Data Acceptance Checks · BE Silver/Gold build
> Data-role checklist re-run on every BE build. It answers one question: is the data that `silver.*` and `gold_staging.*` hand to BQ-1..BQ-4 correct?
> Source of truth for expected values: the DS-01 Zenodo CSV (`9,880` rows, `85` cols), the DS-08 Wikipedia manager-change extract, and the DQ issue log (`docs/02-data-layer/issues.md`, `DQI-xxx`). Rules are `DQ-xxx` in `contracts/dq-rules.yaml`; fixes are `REQ-xx` in [`data-model.md` → Required changes](data-model.md#-required-changes).
> Every number below was measured on the real CSV; the SQL is in [Check SQL](#-check-sql).

## 🧪 Build under test

| Item | Value |
|---|---|
| Build | data engineering build `v0.6.0` (the v0.6.0 commit, `CHANGELOG.md` v0.6.0); on a re-run, record the team repository's `git rev-parse --short HEAD` here |
| Code built | `pipelines/ingestion/run_all.py` (DS-01, DS-08), then `pipelines/transform/run_dbt.py` `main()`: `dbt run`, `bq3_cusum.py`, `dbt test` (WAP gate), promote to `gold.*`, `ops.*` telemetry — unmodified, except that `connect_polaris` was replaced by a function that attaches the DuckDB file as `lake` and the MinIO log and quarantine writes were skipped |
| Profile | `local_test` (`dbt/profiles.yml`), DuckDB file `lake.duckdb` outside the repo, attached as `lake` in place of Polaris (no MinIO: run logs and quarantine not written) |
| Bronze | real Zenodo CSV (`9,880` rows, `0` rejected) and the `26` cached Wikipedia pages at the pinned revisions (`278` rows, `0` rejected; content equal to the data-role extract) |
| Versions | pinned as in `infra/dagster/Dockerfile`: `dbt-core 1.9.4`, `dbt-duckdb 1.11.1`, `duckdb 2.0.1`, `pyarrow 26.0.1`, `pandas 3.1.2`, `beautifulsoup4 4.15.0`, `lxml 6.2.1` |
| `dbt run` | `PASS=17 WARN=0 ERROR=0` |
| `dbt test` (WAP gate) | `PASS=70 WARN=3 ERROR=0` (warns: `test_shots_on_target_exceed_shots` 3 rows, `test_xg_asymmetric_nulls` 1 row, `test_dq027_shots_on_target_share_break` 1 row); gate passed, `5` tables promoted |
| BQ-3 builder | `19,760` rows written to `gold_staging.bq3_team_cusum` |
| Telemetry | `ops.pipeline_runs` `23` rows (2 Bronze, 15 dbt tables, 1 BQ-3, 5 promote), `ops.dq_results` `58` rows (`18` DQ ids, `36` tests without an id, 3 Bronze checks, `WAP_GATE`) |
| `dev` profile (Docker) | fresh stack: `make validate-infra` OK, `make up`, `make ingest-bronze` (DS-01 `9,880`, DS-08 `278` rows to Polaris/Iceberg), `make transform` exit `0` with the same dbt counts, `5` tables promoted; `gold.*` read as `svc_bi` equals the local build, `ops.*` readable, `silver.*` refused (403); Data Health dashboard: `6` of `6` charts return data; SQL Lab cannot read the credentials file; a second run is idempotent |

[How to re-run](#-how-to-re-run) reproduces the `dbt run` and `dbt test` lines and every AC result; the Telemetry row needs `run_dbt.main()` run as in Code built.

Status words: **pass** = data correct for the BQ; **fail** = wrong data reaches a BQ or a stated rule is broken; **warn** = defect present but no BQ reads it today, or a gate gap; **pending 01** = a method choice that `01-problem-framing` must confirm before it is a data finding; **advisory** = an engineering call, not a data requirement.

## 📋 Checks

| ID | What | Expected (source of truth) | Result on data engineering build `v0.6.0` | Status | Link | Owner to fix |
|---|---|---|---|---|---|---|
| AC-01 | Bronze volume | `9,880` rows, `9,880` distinct `_source_row_num` | `9,880` / `9,880` | pass | DS-01 | 03-architecture |
| AC-02 | dbt run and test on real data | `ERROR=0` | `dbt run` `PASS=17 ERROR=0`; `dbt test` `PASS=70 WARN=3 ERROR=0` | pass | DQ-001..030 | 03-architecture |
| AC-03 | `silver.fact_match` grain | `9,880` rows, `match_id` unique, `0` lost to dedup | `9,880` / `9,880` / `0` | pass | DQ-001 | 03-architecture |
| AC-04 | Seasons | `26` seasons × `380` matches | `0` seasons ≠ `380` | pass | DQ-030 | 03-architecture |
| AC-05 | Teams | `46` raw names → `46` `team_id` | `0` ids with > 1 raw name | pass | — | 03-architecture |
| AC-06 | `silver.fact_team_match` grain | `19,760` unique `(match_id, team_id)`; 1 home + 1 away per match | `19,760` / `19,760`; `0` bad matches | pass | DQ-008 | 03-architecture |
| AC-07 | Club-seasons | `520`, each `19` home + `19` away | `0` ≠ `19/19` | pass | DQ-030 | 03-architecture |
| AC-08 | Home/away mirror | opponent row mirrors goals, goal diff, shots, xG | `0` violations | pass | DQ-008 | 03-architecture |
| AC-09 | Goals ↔ result, values = CSV | `0` result, HT, value mismatches | `0` / `0` / `0`; `0` of `9,880` differ from bronze | pass | DQ-004 | 03-architecture |
| AC-10 | Referee names (BQ-2) | `85` raw → `85` `referee_id`; `0` pairs within `2` edits (`DQ-028`) | `85` → `85`; `0` of `3,570` pairs (closest `3` edits); `0` null | pass | DQ-028 | — |
| AC-11 | xG nullable epoch | no xG before `2018-19`; never imputed | `0` before `2018-19`; `2018-19`: `198` home / `197` away | pass | DQ-005, DQ-006, DQI-001 | — |
| AC-12 | No xG in BQ-1 | `0` of `26` seasons usable (`DQI-008`): `gold.bq1_match_outliers` has `has_xg_data` FALSE and `xg_total` NULL on every row (`DQ-016` `0`) | `DQ-016` `0`: `has_xg_data` or `xg_total` set on `0` of `9,880` rows; `0` of `139` multi-axis outliers are xG rows | pass | DQI-008, DQ-016; REQ-01 | — |
| AC-13 | BQ-1 axes and standardisation | Part 1 axes goals, shots on target, cards, fouls (xG excluded, Q-04 default), each z/IQR computed within `season_id`: shots on target per match fall `14.24` (`2012-13`) → `8.92` (`2013-14`) (`DQ-027`) | `4` axes: goals, shots on target, cards, fouls; every mean, sd and quartile uses `WINDOW s AS (PARTITION BY season_id)`, `0` `OVER ()` left; `14.24` → `8.92` (`DQ-027` warns `1`) | pass | DQI-014, DQ-027; REQ-02 | — |
| AC-14 | Kickoff time | `kickoff_ts` in UTC (`CLAUDE.md` §4) | `0` nulls; `4,559` BST rows are UK wall-clock | advisory | DQI-005; REQ-09 (advisory) | 03-architecture |
| AC-15 | Manager tenure (BQ-3) | after REQ-03/04: `315` changes = `239` in season + `76` at a season boundary; of the `239`, `7` cross a calendar year and `24` are in `2024-25`/`2025-26`; `239` of `239` fall on the club's first match on or after a `DS-08` appointment or after a `DS-08` vacancy; ±14 days: `191` of `195` in-season `DS-08` events have a change, `232` of `239` changes have an event | `315` changes = `239` in season + `76`; `7` cross a calendar year, `24` in `2024-25`/`2025-26`; exact placement `239` of `239`; ±14 days: `191` of `195` events, `232` of `239` changes; `DQ-018` `0` | pass | DQI-007, DQ-018, DS-08; REQ-03, REQ-04 | — |
| AC-16 | BQ-3 break ↔ manager change | after REQ-05: (a) `is_caretaker`, `tenure_start_source` present and non-null on `19,760` of `19,760` rows, `tenure_start_source` ∈ {`ds08_appointment`, `unlisted_caretaker`, `spell_start`}, `is_caretaker` TRUE on `375`; (b) `99` flagged breaks in exclusive buckets: `0` at a team's first tenure, `0` at a `spell_start` tenure, `93` within `35` days of a `DS-08` date of the club, `6` at the club's first match after an earlier `DS-08` appointment, `0` other | (a) `19,760` / `19,760` non-null for both, `0` outside the set, `is_caretaker` TRUE on `375`; (b) `99` flagged: `0` first tenure, `0` `spell_start`, `93` within `35` days, `6` first match after an earlier appointment, `0` other | pass | DQI-007; REQ-05 | — |
| AC-17 | BQ-3 chronology / leakage | `team_match_seq` dense and date-ordered; output at match *t* unchanged when matches after *t* are removed | `0` gaps or inversions; recompute on input truncated at `2005-01-01`, `2012-06-30`, `2020-06-17`, `2024-01-01`: `0` rows differ | pass | DQ-011 | — |
| AC-21 | Closed doors (BQ-4) | `is_closed_doors = (crowd_regime = 'closed_doors')`, rule in `data-model.md` → Hygiene Rules: `387` closed, `85` limited, `9,408` normal | `387` closed (all flagged), `85` limited, `9,408` normal (none flagged); `DQ-026` `0` | pass | DQI-013, DQI-004, DQ-026; REQ-07 | — |
| AC-23 | BQ-4 sequencing | `26 × 2 modes × 380` rows; `match_seq` dense, date-ordered | `19,760`; `0` (season, mode) ≠ `380`; `DQ-012` `0` | pass | DQ-012 | — |
| AC-24 | BQ-4 termination | SPRT stops at the first bound crossing (BQ-4: "terminates when sufficient evidence accumulates") | in `40` of `52` (season, mode) runs `sprt_decision` returns to `continue` after crossing a bound | pending 01 | BQ-4; REQ-10 (advisory) | 01-problem-framing, then 03-architecture |
| AC-25 | BQ-2 inputs | every match counted once per scope; min-sample rule applied | `all_time` sums to `9,880` matches; `58` of `85` referees eligible; `242` rows over `6` scopes | pass | — | — |
| AC-26 | DQ catalog enforced by the gate | each kept rule runs with its id: the REQ-11 list `DQ-001`, `DQ-002`, `DQ-007`, `DQ-008`, `DQ-009`, `DQ-011`, `DQ-012`, `DQ-013`, `DQ-016`, `DQ-018`, `DQ-026`, `DQ-027`, `DQ-028`, `DQ-030` | `19` of `19` kept ids run with their id: `18` as dbt tests, one `ops.dq_results` row each; `DQ-011` as the pytest marker `dq_id("DQ-011")` (passes) | pass | REQ-11 | — |
| AC-27 | Reproducible gold | same input → same gold on every fresh build | two fresh builds: `outlier_rank` equal on `9,880` of `9,880` rows, `202` scores shared by more than one match (equal rank); `bq3`, `bq4` identical; BQ-1 z-scores and BQ-2 limits differ in the last float digit (at most `4.4e-15`) | advisory | REQ-12 (advisory) | 03-architecture |
| AC-28 | `gold.dataset_meta` | one row per gold table; `active_caveats` names `DQI-007`, `DQI-008`, `DQI-013` | `4` rows (`bq1`..`bq4`), each naming `DQI-007`, `DQI-008`, `DQI-013` | pass | DQI-007, DQI-008, DQI-013; REQ-13 | — |
| AC-29 | VAR era flag | `is_var_era` true exactly from `2019-20` | `2,660` true, all `2019-20+`; `7,220` false | pass | — | — |

Withdrawn: AC-18, AC-19, AC-20, AC-22.

AC-15 and AC-16 expected values come from a simulated fixed build: Silver of BE `v0.4.0` with the `data-model.md` tenure reference SQL applied (REQ-04, REQ-14), `DS-08` loaded as `bronze.wiki_manager_changes` (REQ-03), and the BQ-3 builder logic unchanged plus the three REQ-05 columns.

AC-15 and AC-16 measured on `v0.6.0` equal those expected values; the `DS-08` rows come from `bronze.wiki_manager_changes`.

**Summary on data engineering build `v0.6.0`:** `22` pass · `0` fail · `0` warn · `1` pending 01 (AC-24) · `2` advisory (AC-14, 27).

## 🔁 How to re-run
Run from `P` (this project's root). Nothing is written inside the repo: dbt `target/`, `logs/` and the DuckDB file go to a scratch copy.

```bash
WORK="$(mktemp -d)"
ZENODO_CSV=/path/to/EPL_Match_Data_2000_2026.csv          # DS-01 landing file, never committed
WIKI_HTML_DIR=/path/to/data/raw/DS-08                      # the 26 pinned pages from `make fetch-data`, never committed

python3 -m venv "$WORK/venv"
"$WORK/venv/bin/pip" install -q duckdb==2.0.1 pyarrow==26.0.1 boto3==1.44.15 jsonschema==4.23.0 \
  dbt-core==1.9.4 dbt-duckdb==1.11.1 pandas==3.1.2 beautifulsoup4==4.15.0 lxml==6.2.1
cp -r dbt pipelines contracts "$WORK/"
export DBT_TARGET=local_test DBT_LOCAL_DUCKDB_PATH="$WORK/epl.duckdb" PYTHONDONTWRITEBYTECODE=1

# 1. Bronze with the team's own parsers (DS-01, DS-08); only schema-valid rows are loaded, as in the Bronze write
(cd "$WORK" && venv/bin/python - "$ZENODO_CSV" "$WIKI_HTML_DIR" "$DBT_LOCAL_DUCKDB_PATH" <<'EOF'
import sys, pathlib, duckdb
from pipelines.ingestion import ingest_zenodo, ingest_wiki_managers as wiki
from pipelines.ingestion.base import read_csv_rows
from pipelines.ingestion.validator import SchemaValidator
headers, rows = read_csv_rows(pathlib.Path(sys.argv[1]))
recs = [ingest_zenodo.parse_zenodo_row(r, n, ingested_at="1970-01-01T00:00:00Z", run_id="acceptance") for n, r in rows]
wrecs = wiki.parse_cache(pathlib.Path(sys.argv[2]), wiki.load_contract(pathlib.Path("contracts")),
                         ingested_at="1970-01-01T00:00:00Z", run_id="acceptance")
wres = SchemaValidator(pathlib.Path("contracts/schemas") / wiki.SCHEMA_FILE).validate_batch(wrecs)
print("DS-01", len(recs), "DS-08", len(wres.valid_records), "rejected", len(wres.rejected_records))
con = duckdb.connect(sys.argv[3]); con.execute("CREATE SCHEMA IF NOT EXISTS bronze")
con.register("t", ingest_zenodo.build_zenodo_arrow(headers, recs))
con.execute("CREATE OR REPLACE TABLE bronze.zenodo_epl_matches_raw AS SELECT * FROM t")
con.register("w", wiki.build_wiki_arrow(wres.valid_records))
con.execute("CREATE OR REPLACE TABLE bronze.wiki_manager_changes AS SELECT * FROM w")
EOF
)

# 2. Silver + gold_staging
(cd "$WORK/dbt" && ../venv/bin/dbt run --project-dir . --profiles-dir .)

# 3. BQ-3 CUSUM, then the dbt tests (WAP gate order)
(cd "$WORK" && venv/bin/python -c "import duckdb,sys; from pipelines.analytics.bq3_cusum import build_bq3_team_cusum_staging as b; print(b(duckdb.connect(sys.argv[1]), alias=None))" "$DBT_LOCAL_DUCKDB_PATH")
(cd "$WORK/dbt" && ../venv/bin/dbt test --project-dir . --profiles-dir .)

# 4. Checks: save the Check SQL block below as $WORK/check.sql
"$WORK/venv/bin/python" - "$DBT_LOCAL_DUCKDB_PATH" "$WORK/check.sql" <<'EOF'
import sys, duckdb
con = duckdb.connect(sys.argv[1])
for stmt in open(sys.argv[2]).read().split(";"):
    lines = stmt.splitlines()
    body = "\n".join(l for l in lines if not l.startswith("--")).strip()
    tags = [l for l in lines if l.startswith("--")]
    if body:
        try:
            res = con.execute(body).fetchall()
        except Exception as e:                      # a failing check prints its error and the run goes on
            res = "ERROR: " + str(e).splitlines()[0]
        print(tags[-1] if tags else "", res)
EOF
```

Record the commit, the `dbt run` and `dbt test` summary lines and each AC result; a status change is a new row in `issues.md` or a closed `REQ-xx` (table below).

## 🧾 Check SQL
DuckDB, against the build file. One query per check; expected value in the table above.

```sql
-- AC-01
SELECT COUNT(*), COUNT(DISTINCT _source_row_num) FROM bronze.zenodo_epl_matches_raw;
-- AC-03
SELECT COUNT(*), COUNT(DISTINCT match_id) FROM silver.fact_match;
SELECT COUNT(*) FROM (SELECT DISTINCT Season, HomeTeam, AwayTeam FROM bronze.zenodo_epl_matches_raw);
-- AC-04
SELECT season_id, COUNT(*) FROM silver.fact_match GROUP BY 1 HAVING COUNT(*) <> 380;
-- AC-05
SELECT team_id FROM (SELECT home_team_id team_id, home_team_raw n FROM staging.stg_zenodo_epl_matches
  UNION SELECT away_team_id, away_team_raw FROM staging.stg_zenodo_epl_matches) GROUP BY 1 HAVING COUNT(DISTINCT n) > 1;
-- AC-06
SELECT COUNT(*), COUNT(DISTINCT (match_id, team_id)) FROM silver.fact_team_match;
SELECT COUNT(*) FROM (SELECT match_id FROM silver.fact_team_match GROUP BY 1 HAVING SUM(is_home::INT) <> 1 OR COUNT(*) <> 2);
-- AC-07
SELECT COUNT(*) FROM (SELECT season_id, team_id FROM silver.fact_team_match GROUP BY 1, 2
  HAVING SUM(is_home::INT) <> 19 OR SUM((NOT is_home)::INT) <> 19);
-- AC-08
SELECT COUNT(*) FROM silver.fact_team_match a JOIN silver.fact_team_match b ON a.match_id = b.match_id AND a.team_id = b.opponent_team_id
WHERE a.goals_for <> b.goals_against OR a.goal_diff <> -b.goal_diff OR a.shots_for <> b.shots_against OR a.xg_for IS DISTINCT FROM b.xg_against;
-- AC-09
SELECT SUM((result <> CASE WHEN home_goals > away_goals THEN 'H' WHEN home_goals = away_goals THEN 'D' ELSE 'A' END)::INT),
       SUM((result_ht <> CASE WHEN home_goals_ht > away_goals_ht THEN 'H' WHEN home_goals_ht = away_goals_ht THEN 'D' ELSE 'A' END)::INT),
       SUM((home_goals_ht > home_goals OR away_goals_ht > away_goals)::INT) FROM silver.fact_match;
SELECT COUNT(*), COUNT(*) FILTER (WHERE f.home_goals <> b.HomeGoal OR f.away_goals <> b.AwayGoal OR f.result <> b.Result
  OR f.match_date <> MAKE_DATE(b.Year::INT, b.Month::INT, b.Day::INT) OR f.home_yellow <> b.HomeYellow OR f.away_yellow <> b.AwayYellow
  OR f.home_red <> b.HomeRed OR f.away_red <> b.AwayRed
  OR f.xg_home IS DISTINCT FROM TRY_CAST(b.XGHome AS DOUBLE) OR f.xg_away IS DISTINCT FROM TRY_CAST(b.XGAway AS DOUBLE))
FROM silver.fact_match f JOIN staging.stg_zenodo_epl_matches s USING (match_id)
JOIN bronze.zenodo_epl_matches_raw b ON b._source_row_num = s._source_row_num;
-- AC-10 (DQ-028: pairs of referees within 2 edits, closest pair)
SELECT (SELECT COUNT(DISTINCT TRIM(Referee)) FROM bronze.zenodo_epl_matches_raw), (SELECT COUNT(*) FROM silver.dim_referee),
       (SELECT COUNT(*) FROM silver.fact_match WHERE referee_id IS NULL);
SELECT COUNT(*) FILTER (WHERE levenshtein(LOWER(a.referee_name_canonical), LOWER(b.referee_name_canonical)) <= 2),
       MIN(levenshtein(LOWER(a.referee_name_canonical), LOWER(b.referee_name_canonical))), COUNT(*)
FROM silver.dim_referee a JOIN silver.dim_referee b ON a.referee_id < b.referee_id;
-- AC-11
SELECT season_id, COUNT(xg_home), COUNT(xg_away) FROM silver.fact_match WHERE season_id <= '2018-19' GROUP BY 1 ORDER BY 1;
-- AC-12 (DQ-016)
SELECT COUNT(*) FILTER (WHERE has_xg_data OR xg_total IS NOT NULL), COUNT(*) FILTER (WHERE (has_xg_data OR xg_total IS NOT NULL) AND season_id = '2018-19'),
       COUNT(*) FILTER (WHERE is_multi_axis_outlier), COUNT(*) FILTER (WHERE is_multi_axis_outlier AND has_xg_data)
FROM gold_staging.bq1_match_outliers;
-- AC-13 (series break, the pooling itself is read in dbt/models/gold/bq1_match_outliers.sql: every OVER () must become OVER (PARTITION BY season_id))
SELECT season_id, ROUND(AVG(home_shots_on_target + away_shots_on_target), 2) FROM silver.fact_match
WHERE season_id BETWEEN '2012-13' AND '2013-14' GROUP BY 1 ORDER BY 1;
-- AC-14 (BST rows: kickoff_ts equals UTC + 1 h)
SELECT COUNT(*) FROM silver.fact_match WHERE timezone('Europe/London', kickoff_ts) <> timezone('UTC', kickoff_ts);
-- AC-15: changes, in season, in season across a calendar year, in season in 2024-25/2025-26
WITH t AS (SELECT *, LAG(season_id) OVER w ps, LAG(match_date) OVER w pd FROM silver.fact_team_match
           WINDOW w AS (PARTITION BY team_id ORDER BY team_match_seq))
SELECT COUNT(*), COUNT(*) FILTER (WHERE season_id = ps), COUNT(*) FILTER (WHERE season_id = ps AND YEAR(match_date) <> YEAR(pd)),
       COUNT(*) FILTER (WHERE season_id = ps AND season_id >= '2024-25') FROM t WHERE is_manager_change;
-- AC-15, AC-16 vs DS-08: in-season event = vacancy (else appointment) date after the team's first and up to its last match of that season
-- DS-08 rows: bronze.wiki_manager_changes (REQ-03)
CREATE TEMP VIEW ds08 AS
SELECT d.team_id, w.season_id, w.vacancy_date::DATE vac, w.appointment_date::DATE app
FROM bronze.wiki_manager_changes w JOIN silver.dim_team d ON d.team_name_canonical = w.team;
CREATE TEMP VIEW wiki AS
SELECT ds08.* FROM ds08
JOIN (SELECT season_id, team_id, MIN(match_date) f, MAX(match_date) l FROM silver.fact_team_match GROUP BY 1, 2) s USING (season_id, team_id)
WHERE COALESCE(vac, app) > s.f AND COALESCE(vac, app) <= s.l;
CREATE TEMP VIEW mc AS SELECT * FROM (SELECT *, LAG(season_id) OVER (PARTITION BY team_id ORDER BY team_match_seq) ps
  FROM silver.fact_team_match) WHERE is_manager_change AND season_id = ps;
-- AC-15 exact placement: first match on or after an appointment, or first match after a vacancy
SELECT COUNT(*) FILTER (WHERE EXISTS (SELECT 1 FROM ds08 WHERE ds08.team_id = mc.team_id AND (
    mc.match_date = (SELECT MIN(t.match_date) FROM silver.fact_team_match t WHERE t.team_id = mc.team_id AND t.match_date >= ds08.app)
 OR mc.match_date = (SELECT MIN(t.match_date) FROM silver.fact_team_match t WHERE t.team_id = mc.team_id AND t.match_date > ds08.vac)))),
       COUNT(*) FROM mc;
-- AC-15 ±14 days: events with a change, changes with an event
SELECT COUNT(*) FILTER (WHERE EXISTS (SELECT 1 FROM mc WHERE mc.team_id = wiki.team_id
  AND LEAST(ABS(DATEDIFF('day', mc.match_date, app)), ABS(DATEDIFF('day', mc.match_date, vac))) <= 14)), COUNT(*) FROM wiki;
SELECT COUNT(*) FILTER (WHERE EXISTS (SELECT 1 FROM wiki WHERE wiki.team_id = mc.team_id
  AND LEAST(ABS(DATEDIFF('day', mc.match_date, app)), ABS(DATEDIFF('day', mc.match_date, vac))) <= 14)), COUNT(*) FROM mc;
-- AC-16 (a): the REQ-05 columns exist and are populated (errors while they are absent = fail)
SELECT COUNT(*), COUNT(is_caretaker), COUNT(tenure_start_source),
       COUNT(*) FILTER (WHERE tenure_start_source NOT IN ('ds08_appointment', 'unlisted_caretaker', 'spell_start')),
       COUNT(*) FILTER (WHERE is_caretaker), COUNT(*) FILTER (WHERE break_near_manager_change)
FROM gold_staging.bq3_team_cusum;
-- AC-16 (b): flagged breaks against DS-08 dates, exclusive buckets (first match wins)
SELECT CASE WHEN b.tenure_id = (SELECT ARG_MIN(x.tenure_id, x.team_match_seq) FROM silver.fact_team_match x WHERE x.team_id = b.team_id)
              THEN '1 first tenure of the team in the data'
            WHEN b.tenure_start_source = 'spell_start' THEN '2 spell_start tenure'
            WHEN EXISTS (SELECT 1 FROM ds08 WHERE ds08.team_id = b.team_id
                   AND LEAST(ABS(DATEDIFF('day', b.match_date, app)), ABS(DATEDIFF('day', b.match_date, vac))) <= 35)
              THEN '3 within 35 days of a DS-08 date of the club'
            WHEN b.is_manager_change AND EXISTS (SELECT 1 FROM ds08 WHERE ds08.team_id = b.team_id AND b.match_date =
                   (SELECT MIN(t.match_date) FROM silver.fact_team_match t WHERE t.team_id = b.team_id AND t.match_date >= ds08.app))
              THEN '4 first match after an earlier DS-08 appointment'
            ELSE '5 other' END AS bucket, COUNT(*)
FROM gold_staging.bq3_team_cusum b WHERE break_near_manager_change GROUP BY 1 ORDER BY 1;
-- AC-17: Python — run compute_cusum_rows on the builder's input filtered to match_date <= cutoff and compare to the full run
-- AC-21
SELECT CASE WHEN match_date BETWEEN '2020-12-02' AND '2021-01-03' OR match_date BETWEEN '2021-05-17' AND '2021-05-23' THEN 'limited'
            WHEN match_date BETWEEN '2020-06-17' AND '2021-05-23' THEN 'closed_doors' ELSE 'normal' END regime,
       is_closed_doors, COUNT(*) FROM silver.fact_match GROUP BY ALL ORDER BY ALL;
-- AC-23
SELECT COUNT(*) FROM (SELECT season_id, sprt_mode FROM gold_staging.bq4_home_advantage_sprt GROUP BY 1, 2
  HAVING COUNT(*) <> 380 OR COUNT(DISTINCT match_seq) <> 380);
-- AC-24
WITH x AS (SELECT season_id, sprt_mode, sprt_decision, MAX((sprt_decision <> 'continue')::INT) OVER (PARTITION BY season_id, sprt_mode
             ORDER BY match_seq ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) crossed FROM gold_staging.bq4_home_advantage_sprt)
SELECT COUNT(DISTINCT (season_id, sprt_mode)) FROM x WHERE crossed = 1 AND sprt_decision = 'continue';
-- AC-25
SELECT SUM(matches_officiated), COUNT(*) FILTER (WHERE eligible_min_sample) FROM gold_staging.bq2_referee_anom WHERE scope_key = 'all_time';
-- AC-27 (ties)
SELECT COUNT(*) FROM (SELECT multi_axis_score FROM gold_staging.bq1_match_outliers GROUP BY 1 HAVING COUNT(*) > 1);
-- AC-28
SELECT table_name, row_count, active_caveats FROM gold_staging.dataset_meta;
-- AC-29
SELECT season_id >= '2019-20', is_var_era, COUNT(*) FROM silver.fact_match GROUP BY ALL;
```

## 📌 Findings for 03
Each failed or warned check maps to one requirement of the canonical list in [`data-model.md` → Required changes](data-model.md#-required-changes) (owner, change, expected value). Done = the AC turns `pass` on the next build.

| AC | Status on data engineering build `v0.6.0` | REQ |
|---|---|---|
| AC-12 | pass | REQ-01 |
| AC-13 | pass | REQ-02 |
| AC-14 | advisory | REQ-09 (advisory) |
| AC-15 | pass | REQ-03, REQ-04 |
| AC-16 | pass | REQ-05 |
| AC-21 | pass | REQ-07 |
| AC-24 | pending 01 | REQ-10 (advisory) |
| AC-26 | pass | REQ-11 |
| AC-27 | advisory | REQ-12 (advisory) |
| AC-28 | pass | REQ-13 |
| How to re-run | pass | REQ-15 (advisory) |
