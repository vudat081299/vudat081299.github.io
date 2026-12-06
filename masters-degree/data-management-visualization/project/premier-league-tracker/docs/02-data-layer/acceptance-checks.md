# ✅ DL-09 · Data Acceptance Checks · BE Silver/Gold build
> Data-role checklist re-run on every BE build. It answers one question: is the data that `silver.*` and `gold_staging.*` hand to BQ-1..BQ-4 correct?
> Source of truth for expected values: the DS-01 Zenodo CSV (`9,880` rows, `85` cols), the DS-08 Wikipedia manager-change extract, and the DQ issue log (`docs/02-data-layer/issues.md`, `DQI-xxx`). Rules are `DQ-xxx` in `contracts/dq-rules.yaml`; fixes are `REQ-xx` in [`data-model.md` → Required changes](data-model.md#-required-changes).
> Every number below was measured on the real CSV; the SQL is in [Check SQL](#-check-sql).

## 🧪 Build under test

| Item | Value |
|---|---|
| Commit | `d3fff27` (`git rev-parse --short HEAD`) |
| Code built | `dbt/` (all models + tests), `pipelines/analytics/bq3_cusum.py` (`build_bq3_team_cusum_staging`, `alias=None`) — unmodified |
| Profile | `local_test` (`dbt/profiles.yml`), DuckDB file outside the repo |
| Bronze | real Zenodo CSV loaded into `bronze.zenodo_epl_matches_raw` with BE's own `ingest_zenodo.parse_zenodo_row` + `build_zenodo_arrow` |
| Versions | pinned as in `infra/dagster/Dockerfile`: `dbt-core 1.9.4`, `dbt-duckdb 1.11.1`, `duckdb 2.0.1`, `pyarrow 26.0.1` |
| `dbt build` | `PASS=58 WARN=2 ERROR=0` (warns: `test_shots_on_target_exceed_shots` 3 rows, `test_xg_asymmetric_nulls` 1 row) |
| BQ-3 builder | `19,760` rows written to `gold_staging.bq3_team_cusum` |

Status words: **pass** = data correct for the BQ; **fail** = wrong data reaches a BQ or a stated rule is broken; **warn** = defect present but no BQ reads it today, or a gate gap; **pending 01** = a method choice that `01-problem-framing` must confirm before it is a data finding; **advisory** = an engineering call, not a data requirement.

## 📋 Checks

| ID | What | Expected (source of truth) | Result on `d3fff27` | Status | Link | Owner to fix |
|---|---|---|---|---|---|---|
| AC-01 | Bronze volume | `9,880` rows, `9,880` distinct `_source_row_num` (CSV) | `9,880` / `9,880` | pass | DS-01 | 03-architecture |
| AC-02 | dbt build on real data | builds with `ERROR=0` | `PASS=58 WARN=2 ERROR=0` | pass | DQ-001..012 | 03-architecture |
| AC-03 | `silver.fact_match` grain | `9,880` rows; `match_id` unique; no row lost to dedup (CSV has `9,880` distinct `(Season, HomeTeam, AwayTeam)`) | `9,880` rows, `9,880` distinct `match_id`, `0` collisions | pass | DQ-001 | 03-architecture |
| AC-04 | Seasons | `26` seasons `2000-01..2025-26`, `380` matches each; `dim_season` `26` rows | `26`, `2000-01..2025-26`, `0` seasons ≠ `380`, `dim_season` `26` | pass | DQ-009 | 03-architecture |
| AC-05 | Teams | distinct raw team names = distinct `team_id` (no slug merge/split); CSV has `46` distinct `HomeTeam` names | `46` raw → `46` `team_id`, `0` ids with >1 raw name | pass | — | 03-architecture |
| AC-06 | `silver.fact_team_match` grain | `19,760` = `2 × 9,880`; `(match_id, team_id)` unique; each match exactly 1 home + 1 away row | `19,760`; `19,760` distinct; `0` bad matches | pass | DQ-008 | 03-architecture |
| AC-07 | Club-seasons | `520` = `20 × 26`; each club-season `19` home + `19` away; `fact_team_season_summary` `520` unique | `520`; `0` ≠ `19/19`; summary `520` / `520` distinct | pass | DQ-009 | 03-architecture |
| AC-08 | Home/away mirror | opponent row mirrors goals, goal diff, shots, xG; points per match ∈ `{2, 3}` | `0` mirror violations; `0` matches with points ∉ `{2,3}` | pass | DQ-008 | 03-architecture |
| AC-09 | Goals ↔ result | FT and HT result agree with score; HT ≤ FT; values equal the CSV | `0` / `0` / `0`; goals, result, date, cards, xG equal the bronze CSV values on all `9,880` rows (joined by `_source_row_num`): `0` differ | pass | DQ-004 | 03-architecture |
| AC-10 | Referee normalisation (BQ-2) | every match has a referee; variants merged; CSV has `85` distinct `Referee` names and `0` pairs with difflib ratio ≥ `0.85` (`DQ-028`) | raw `85` → `referee_id` `85` → `dim_referee` `85`; `0` pairs with difflib ratio ≥ `0.85`; `0` null/unknown | pass | DQ-028; Q-01 closed (`AGENTS.md`) | — |
| AC-11 | xG nullable epoch | no xG before `2018-19`; `2018-19` partial; never imputed | `0` non-null before `2018-19`; `2018-19`: `198` home / `197` away (1 asymmetric row) | pass | DQ-005, DQ-006, DQI-001 | — |
| AC-12 | xG plausibility (BQ-1) | xG feeds BQ-1 only in seasons where `silver.dim_season.xg_usable` (coverage ≥ `0.95`, corr(xG, goals) ≥ `0.3` and corr(xG, SoT) ≥ `0.3` at team-match level; raw xG stays in silver): today no season, so `has_xg_data` true for `0` matches | BE keeps xG: corr(xG, goals) `0.009..0.090` and corr(xG, SoT) `0.002..0.068` for `2019-20..2025-26` (`0.558` / `0.647` in `2018-19`); `bq1_match_outliers.has_xg_data` (both xG non-null) is true for `2,857` matches = `197` in `2018-19` (`52 %` coverage) + `2,660` in `2019-20..2025-26` (not attributable to their match), and each scores the shots/xG axis with xG; `20` of `51` multi-axis outliers are xG rows; `dataset_meta` caveat names only L-01 | **fail** | DQI-008, DQ-015, DQ-016; REQ-01, REQ-13 | 03-architecture |
| AC-13 | BQ-1 axes match the BQ | BQ-1 asks goals, shots on target, cards, fouls, xG; SoT has a definition step at `2013-14` so z-scores must not pool across it | axes are goals, xG-or-total-shots, weighted cards; SoT and fouls are not axes; z-scores pooled over all `26` seasons while SoT per match falls `14.24` (`2012-13`) → `8.92` (`2013-14`) | pending 01 | DQI-014, DQ-027, BQ-1; REQ-02 | 01-problem-framing, then 03-architecture |
| AC-14 | Kickoff time | `kickoff_ts` non-null; trailing colon repaired; stored in UTC (`CLAUDE.md` §4) | `0` nulls; `18:30:` repaired (1 row); `kickoff_ts` is UK wall-clock: `4,559` rows differ from UTC by 1 h (BST) | **fail** | DQI-005, DQ-032; REQ-09 | 03-architecture |
| AC-15 | Manager tenure (BQ-3) | manager changes on their real dates (DS-08 Wikipedia: `195` in-season events) | `is_manager_change` `199` = `168` in-season + `31` between seasons; all `168` in-season changes fall on the team's first match of a calendar year (all in January); `0` in `2024-25`/`2025-26`; exact placement: `4` of `168` BE in-season changes fall on the team's first match on or after a DS-08 appointment date; ±14 days: `21` of `195` DS-08 events have a BE change within 14 days of the vacancy or appointment date, and `21` of `168` BE changes have such an event | **fail** | DQI-007, DQ-017, DQ-018, DS-08; REQ-03, REQ-04 | 03-architecture |
| AC-16 | BQ-3 break ↔ manager change | `break_near_manager_change` true only near a real change | `87` breaks flagged, in exclusive buckets (first match wins): `10` at a team's first tenure in the data (no change); `16` at a January tenure start that is also within 35 days of a DS-08 in-season event; `50` at a January tenure start with no DS-08 event within 35 days (Zenodo artefact); `2` other, within 35 days of a DS-08 event; `9` other | **fail** | DQI-007; REQ-05 | 03-architecture |
| AC-17 | BQ-3 chronology / leakage | `team_match_seq` dense and date-ordered; output at match *t* unchanged when matches after *t* are removed | `0` gaps, `0` date inversions, `0` teams twice on a date; recompute on input truncated at `2005-01-01`, `2012-06-30`, `2020-06-17`, `2024-01-01`: `0` rows differ; input-order shuffle: `0` differ; stored = recomputed on `19,760` rows | pass | DQ-011 | — |
| AC-18 | Season summary (DQI-009) | BE published `silver.fact_team_season_summary` equals the season's own matches: P/W/D/L/GF/GA, Pts = `3W+D`, Pos = `RANK()` by Pts, GD, GF (official points deductions aside; definitions in `data-model.md` → Season standings) | `20` of `520` club-seasons differ on P/W/D/L/GF/GA/Pts/Pos = `13` wrong on W/D/L/GF/GA (`10` in `2024-25`: `7` of the `8` clubs also in `2023-24` carry exactly their `2023-24` W/D/L/GF/GA, e.g. `tottenham`, `newcastle`, plus `2` promoted clubs; `5` duplicated positions; and `2001-02`, `2002-03`, `2009-10` one each) + `2` raw position errors (`2005-06`, `2008-09`) + `5` rows from `2` official deductions (`2009-10` `portsmouth` `−9` points; `2023-24` `everton` `−8` seen as its position, which shifts `bournemouth`, `fulham`, `wolves` one place each). Raw columns overall: home side wrong in `22`, away side in `3` club-seasons (`DQ-019` `25`). No gold model reads the table yet | **fail** | DQI-009, DQI-002, DQ-019, DQ-020; REQ-06 | 03-architecture |
| AC-19 | `Round` usage (DQI-010) | no BQ orders or windows by `round_num` | BQ-3/BQ-4 order by date, kickoff, `match_id`: OK. But `round_num` is exposed in `fact_match`/`fact_team_match` without caveat: distinct rounds per season `24..35` from `2019-20` (`37..38` before), a team up to `5` times in one round, `705` team-match steps where round goes backwards in time | warn | DQI-010, DQ-021; REQ-08 | 03-architecture |
| AC-20 | `WeekDay` (DQI-011) | `week_day` = weekday of `match_date` | `1,849` mismatches (`1,843` from `2019-20`, `6` before); passed through to `fact_match`; no gold use | warn | DQI-011, DQ-022; REQ-08 | 03-architecture |
| AC-21 | Closed doors (BQ-4) | `is_closed_doors = (crowd_regime = 'closed_doors')`, rule in `data-model.md` → Hygiene rules (window dates pending a pinned source, Q-02) → `447` closed, `25` capped | BE uses `attendance = 0` → `363`; `86` closed-doors matches (all `2019-20` restart, attendance > 0) not flagged; `2` May 2021 capped matches recorded with attendance `0` flagged; `88` disagreements (`DQ-026`) | **fail** | DQI-013, DQI-004, DQ-025, DQ-026; REQ-07 | 03-architecture |
| AC-22 | Attendance repeated (DQI-012) | Attendance not used by a BQ | `521` rows repeat the previous row's non-zero crowd at another ground (`514` outside `crowd_regime = 'capped'`, `DQ-024`; the other `7` are official cap values); `gold_staging.bq4_home_advantage_sprt.attendance` carries it on all `19,760` rows | warn | DQI-012, DQ-024; REQ-08 | 03-architecture |
| AC-23 | BQ-4 sequencing | `26 × 2 modes × 380` rows; `match_seq` dense, date-ordered; season win rate = recomputed | `19,760`; `0` (season, mode) ≠ `380`; `0` inversions; `2020-21` home-win rate `0.3789` = `144/380` | pass | DQ-012 | — |
| AC-24 | BQ-4 termination | SPRT stops at the first bound crossing (BQ-4: "terminates when sufficient evidence accumulates") | LLR keeps accumulating after a crossing; in `40` of `52` (season, mode) runs `sprt_decision` returns to `continue` after crossing a bound | pending 01 | BQ-4; REQ-10 (advisory) | 01-problem-framing, then 03-architecture |
| AC-25 | BQ-2 inputs | every match counted once per scope; min-sample rule applied | `all_time` scope sums to `9,880` matches; `58` of `85` referees eligible (≥ `20` matches); `242` rows over `6` scopes | pass | — | — |
| AC-26 | DQ catalog enforced by the gate | `DQ-008`, `DQ-009`, `DQ-012` run as `dbt test` | not implemented: `unique(match_id, team_id)` (DQ-008), `unique(season_id, team_id)` + `count = 20 × seasons` (DQ-009), monotonic `match_seq` (DQ-012); values pass today (AC-06, AC-07, AC-23) but nothing blocks a regression | **fail** | DQ-008, DQ-009, DQ-012; REQ-11 | 03-architecture |
| AC-27 | Reproducible gold | same input → same gold on every fresh build | silver, bq3, bq4 identical across fresh builds; `bq1.outlier_rank` differs on `91`..`110` rows (≤ `5` places) between two fresh builds (same or newer `dbt-core`); `bq2` limits differ in the last float digits (`0` status changes). About `1,675` scores are shared by more than one match, so near-ties rank by float summation noise | advisory | REQ-12 (advisory) | 03-architecture |
| AC-28 | `gold.dataset_meta` | one row per gold table, caveats current | `3` rows in `local_test` (bq3 row skipped: builder checks catalog `memory`, the local catalog is the DuckDB file name); caveat text lacks DQI-007/008 | warn | DQI-007, DQI-008; REQ-13 | 03-architecture |
| AC-29 | VAR era flag | `is_var_era` true exactly from `2019-20` | `2,660` true, all `2019-20+`; `7,220` false, all earlier | pass | — | — |

**Summary on `d3fff27`:** `15` pass · `7` fail (AC-12, 14, 15, 16, 18, 21, 26) · `4` warn (AC-19, 20, 22, 28) · `2` pending 01 (AC-13, 24) · `1` advisory (AC-27).

## 🔁 How to re-run
Run from `P` (this project's root). Nothing is written inside the repo: dbt `target/`, `logs/` and the DuckDB file go to a scratch copy (they are not git-ignored here).

```bash
WORK="$(mktemp -d)"
ZENODO_CSV=/path/to/EPL_Match_Data_2000_2026.csv          # DS-01 landing file, never committed

python3 -m venv "$WORK/venv"
"$WORK/venv/bin/pip" install -q duckdb==2.0.1 pyarrow==26.0.1 boto3==1.44.15 jsonschema==4.23.0 \
  dbt-core==1.9.4 dbt-duckdb==1.11.1
cp -r dbt pipelines "$WORK/"
export DBT_TARGET=local_test DBT_LOCAL_DUCKDB_PATH="$WORK/epl.duckdb" PYTHONDONTWRITEBYTECODE=1

# 1. Bronze with BE's own parser
(cd "$WORK" && venv/bin/python - "$ZENODO_CSV" "$DBT_LOCAL_DUCKDB_PATH" <<'EOF'
import sys, pathlib, duckdb
from pipelines.ingestion import ingest_zenodo
from pipelines.ingestion.base import read_csv_rows
headers, rows = read_csv_rows(pathlib.Path(sys.argv[1]))
recs = [ingest_zenodo.parse_zenodo_row(r, n, ingested_at="1970-01-01T00:00:00Z", run_id="acceptance") for n, r in rows]
con = duckdb.connect(sys.argv[2]); con.execute("CREATE SCHEMA IF NOT EXISTS bronze")
con.register("t", ingest_zenodo.build_zenodo_arrow(headers, recs))
con.execute("CREATE OR REPLACE TABLE bronze.zenodo_epl_matches_raw AS SELECT * FROM t")
EOF
)

# 2. Silver + gold_staging + dbt tests
(cd "$WORK/dbt" && ../venv/bin/dbt build --project-dir . --profiles-dir .)

# 3. BQ-3 CUSUM
(cd "$WORK" && venv/bin/python -c "import duckdb,sys; from pipelines.analytics.bq3_cusum import build_bq3_team_cusum_staging as b; print(b(duckdb.connect(sys.argv[1]), alias=None))" "$DBT_LOCAL_DUCKDB_PATH")

# 4. Checks: save the Check SQL block below as $WORK/check.sql (put the DS-08 parquet path in its SET VARIABLE line)
"$WORK/venv/bin/python" - "$DBT_LOCAL_DUCKDB_PATH" "$WORK/check.sql" <<'EOF'
import sys, duckdb
con = duckdb.connect(sys.argv[1])
for stmt in open(sys.argv[2]).read().split(";"):
    lines = stmt.splitlines()
    body = "\n".join(l for l in lines if not l.startswith("--")).strip()
    tags = [l for l in lines if l.startswith("--")]
    if body:
        print(tags[-1] if tags else "", con.execute(body).fetchall())
EOF
```

Record the commit, the `dbt build` summary line and each AC result; a status change is a new row in `issues.md` or a closed `REQ-xx` (table below).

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
-- AC-10 (near-duplicates: difflib.SequenceMatcher ratio >= 0.85 over dim_referee names, in Python)
SELECT (SELECT COUNT(DISTINCT TRIM(Referee)) FROM bronze.zenodo_epl_matches_raw), (SELECT COUNT(*) FROM silver.dim_referee),
       (SELECT COUNT(*) FROM silver.fact_match WHERE referee_id IS NULL);
-- AC-11, AC-12
SELECT season_id, COUNT(xg_home), COUNT(xg_away) FROM silver.fact_match GROUP BY 1 ORDER BY 1;
SELECT season_id, ROUND(CORR(xg_for, goals_for), 3), ROUND(CORR(xg_for, shots_on_target_for), 3)
FROM silver.fact_team_match WHERE season_id >= '2018-19' GROUP BY 1 ORDER BY 1;
SELECT COUNT(*) FILTER (WHERE has_xg_data), COUNT(*) FILTER (WHERE has_xg_data AND season_id >= '2019-20'),
       COUNT(*) FILTER (WHERE is_multi_axis_outlier), COUNT(*) FILTER (WHERE is_multi_axis_outlier AND has_xg_data)
FROM gold_staging.bq1_match_outliers;
-- AC-13
SELECT season_id, ROUND(AVG(home_shots_on_target + away_shots_on_target), 2) FROM silver.fact_match
WHERE season_id BETWEEN '2011-12' AND '2014-15' GROUP BY 1 ORDER BY 1;
-- AC-14 (BST rows: kickoff_ts equals UTC + 1 h)
SELECT COUNT(*) FROM silver.fact_match WHERE timezone('Europe/London', kickoff_ts) <> timezone('UTC', kickoff_ts);
-- AC-15
WITH t AS (SELECT *, LAG(season_id) OVER w ps, LAG(match_date) OVER w pd FROM silver.fact_team_match
           WINDOW w AS (PARTITION BY team_id ORDER BY team_match_seq))
SELECT COUNT(*), COUNT(*) FILTER (WHERE season_id = ps), COUNT(*) FILTER (WHERE season_id = ps AND YEAR(match_date) <> YEAR(pd)),
       COUNT(*) FILTER (WHERE season_id = ps AND season_id >= '2024-25') FROM t WHERE is_manager_change;
-- AC-15, AC-16 vs DS-08: in-season event = vacancy (else appointment) date after the team's first and up to its last match of that season
SET VARIABLE wiki_parquet = '/path/to/wiki_manager_changes.parquet';
CREATE TEMP VIEW wiki AS
SELECT d.team_id, w.vacancy_date::DATE vac, w.appointment_date::DATE app
FROM read_parquet(getvariable('wiki_parquet')) w JOIN silver.dim_team d ON d.team_name_canonical = w.team
JOIN (SELECT season_id, team_id, MIN(match_date) f, MAX(match_date) l FROM silver.fact_team_match GROUP BY 1, 2) s
  ON s.season_id = w.season_id AND s.team_id = d.team_id
WHERE COALESCE(w.vacancy_date, w.appointment_date)::DATE > s.f AND COALESCE(w.vacancy_date, w.appointment_date)::DATE <= s.l;
CREATE TEMP VIEW mc AS SELECT * FROM (SELECT *, LAG(season_id) OVER (PARTITION BY team_id ORDER BY team_match_seq) ps
  FROM silver.fact_team_match) WHERE is_manager_change AND season_id = ps;
SELECT COUNT(*) FILTER (WHERE EXISTS (SELECT 1 FROM mc WHERE mc.team_id = wiki.team_id
  AND LEAST(ABS(DATEDIFF('day', mc.match_date, app)), ABS(DATEDIFF('day', mc.match_date, vac))) <= 14)), COUNT(*) FROM wiki;
SELECT COUNT(*) FILTER (WHERE EXISTS (SELECT 1 FROM read_parquet(getvariable('wiki_parquet')) w JOIN silver.dim_team d ON d.team_name_canonical = w.team
  WHERE d.team_id = mc.team_id AND mc.match_date = (SELECT MIN(t.match_date) FROM silver.fact_team_match t
    WHERE t.team_id = mc.team_id AND t.match_date >= w.appointment_date::DATE))), COUNT(*) FROM mc;
SELECT COUNT(*) FILTER (WHERE EXISTS (SELECT 1 FROM wiki WHERE wiki.team_id = mc.team_id
  AND LEAST(ABS(DATEDIFF('day', mc.match_date, app)), ABS(DATEDIFF('day', mc.match_date, vac))) <= 14)), COUNT(*) FROM mc;
SELECT CASE WHEN tenure_start_date = (SELECT MIN(x.match_date) FROM silver.fact_team_match x WHERE x.team_id = b.team_id) THEN '1 first tenure in data'
            WHEN MONTH(tenure_start_date) = 1 AND near THEN '2 January start, near a DS-08 event'
            WHEN MONTH(tenure_start_date) = 1 THEN '3 January start (Zenodo artefact)'
            WHEN near THEN '4 other, near a DS-08 event'
            ELSE '5 other' END AS bucket, COUNT(*)
FROM (SELECT b.*, EXISTS (SELECT 1 FROM wiki WHERE wiki.team_id = b.team_id
        AND LEAST(ABS(DATEDIFF('day', b.match_date, app)), ABS(DATEDIFF('day', b.match_date, vac))) <= 35) AS near
      FROM gold_staging.bq3_team_cusum b WHERE break_near_manager_change) b
GROUP BY 1 ORDER BY 1;
-- AC-17: Python — run compute_cusum_rows on the builder's input filtered to match_date <= cutoff and compare to the full run
-- AC-18
WITH rc AS (SELECT season_id, team_id, COUNT(*) p, SUM((goals_for > goals_against)::INT) w, SUM((goals_for = goals_against)::INT) d,
              SUM((goals_for < goals_against)::INT) l, SUM(goals_for) gf, SUM(goals_against) ga, SUM(points_earned) pts
            FROM silver.fact_team_match GROUP BY 1, 2),
     rk AS (SELECT *, RANK() OVER (PARTITION BY season_id ORDER BY pts DESC, gf - ga DESC, gf DESC) rnk FROM rc)
SELECT s.season_id, COUNT(*) FROM silver.fact_team_season_summary s JOIN rk USING (season_id, team_id)
WHERE season_played <> p OR season_win <> w OR season_draw <> d OR season_loss <> l OR season_gf <> gf OR season_ga <> ga
   OR season_points <> pts OR season_pos <> rnk GROUP BY ROLLUP (s.season_id) ORDER BY 1 NULLS LAST;
-- AC-19
SELECT season_id >= '2019-20', MIN(n), MAX(n) FROM (SELECT season_id, COUNT(DISTINCT round_num) n FROM silver.fact_match GROUP BY 1) GROUP BY 1;
-- AC-20
SELECT COUNT(*), COUNT(*) FILTER (WHERE season_id >= '2019-20') FROM silver.fact_match WHERE week_day <> STRFTIME(match_date, '%a');
-- AC-21
SELECT CASE WHEN match_date BETWEEN '2021-05-17' AND '2021-05-23' THEN 'capped'
            WHEN match_date BETWEEN '2020-12-02' AND '2021-01-03' THEN CASE WHEN attendance > 0 THEN 'capped' ELSE 'closed_doors' END
            WHEN match_date BETWEEN '2020-06-17' AND '2021-05-23' THEN 'closed_doors' ELSE 'normal' END regime,
       is_closed_doors, COUNT(*) FROM silver.fact_match GROUP BY ALL ORDER BY ALL;
-- AC-22
WITH l AS (SELECT Attendance a, HomeStadium st, LAG(Attendance) OVER o pa, LAG(HomeStadium) OVER o pst
           FROM bronze.zenodo_epl_matches_raw WINDOW o AS (ORDER BY _source_row_num))
SELECT COUNT(*) FROM l WHERE a = pa AND a > 0 AND st <> pst;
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

| AC | Status on `d3fff27` | REQ |
|---|---|---|
| AC-12 | fail | REQ-01, REQ-13 |
| AC-13 | pending 01 | REQ-02 |
| AC-14 | fail | REQ-09 |
| AC-15 | fail | REQ-03, REQ-04 |
| AC-16 | fail | REQ-05 |
| AC-18 | fail | REQ-06 |
| AC-19 | warn | REQ-08 |
| AC-20 | warn | REQ-08 |
| AC-21 | fail | REQ-07 |
| AC-22 | warn | REQ-08 |
| AC-24 | pending 01 | REQ-10 (advisory) |
| AC-26 | fail | REQ-11 |
| AC-27 | advisory | REQ-12 (advisory) |
| AC-28 | warn | REQ-13 |
| How to re-run | advisory | REQ-15 (advisory) |
