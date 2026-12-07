# Premier League 2000-01..2025-26: anomalies, structural breaks and home advantage

Retrospective audit of 9,880 Premier League matches with four statistical methods, on a lakehouse built for it.
Every number below comes from one frozen run (`docs/data-freeze.md`); rerun with `make run` and compare with
`results/` (or `gold.*`). Figures are drawn by the pipeline into `results/fig/` (not committed: derived from
CC BY-NC data); the Superset dashboards show the same tables.

Chapter map (page outline): 1 problem · 2 sources · 3 architecture · 4 data model · 5 data quality ·
6 locked plan · 7 verification · 8-11 one chapter per BQ · 12 limitations · 13 reproducibility.

## 1. Problem and the four acts

Overarching question: which anomalies, structural changes and biases shaped the Premier League over 26
seasons, and how did two shocks, VAR (2019-20) and the fanless season (2020-21), change them?

- It is an audit of matches already played, not a forecast: every conclusion is an observation or a hypothesis, never a causal claim.
- Four business questions (BQ), set by the team's product members and kept verbatim: `docs/questions.md`.
- Four acts: 1 baseline of a stable league (EDA) · 2 matches and referees off the baseline (BQ-1, BQ-2) ·
  3 breaks in a team's form over time (BQ-3) · 4 two experiments the league ran on itself (BQ-4).
- Act 1 baseline (`docs/eda-findings.md`): home wins among decisive matches 0.622 before VAR, 0.582 in VAR
  seasons with crowds, 0.497 behind closed doors; goals per match fit a Poisson (variance/mean 1.03), cards
  are mildly overdispersed (1.07–1.11), shots and fouls more (1.26–1.29); yellow cards per match 3.15 before VAR, 3.75 in VAR seasons with crowds.
- Rule kept from the team document: a pipeline step exists only if it produces a column a BQ uses.
- Scope, deliverables and what is out of scope: `docs/scope.md`.

## 2. Sources and licences

| Id | Source | Version pin | Licence |
|---|---|---|---|
| DS-01 | Zenodo record 22055597, `EPL_Match_Data_2000_2026.csv` | v1.1.0, SHA-256 checked on every run | CC BY-NC 4.0 |
| DS-02 | 26 Wikipedia season articles, table "Managerial changes" | revision id per page, stored per run | CC BY-SA 4.0 |
| ref | crowd-restriction calendar 2020-21 (`pipelines/common/calendar.py`) | dates with sources in `docs/data-card.md` | facts |

- DS-02 exists because BQ-3 needs vacancy dates and DS-01 has none (its manager columns change only at the first match of a calendar year).
- Three large defects of the data: xG does not belong to its match from 2019-20 (DQ-301); Attendance is wrong for
  behind-closed-doors matches (DQ-104); the team document names columns the file does not have (FTHG, HY, xGH…).
- Raw files are never committed; scripts, checksums and invented samples are. Details: `docs/sources.md`,
  `docs/licences.md`, `docs/data-dictionary.md` (85 columns).

## 3. Lakehouse architecture

- MinIO (S3) + Apache Iceberg tables + Apache Polaris REST catalog (PostgreSQL) · dbt-duckdb · Dagster · Superset, on Docker Compose on one laptop.
- Why a lakehouse when the data is 4.5 MB: the course assesses data management (versioned tables, lineage,
  least privilege, a quality gate), and the same design holds when sources grow; DuckDB keeps compute light.
- Three Polaris principals with credential vending: `svc_ingest` appends to bronze, `svc_transform` writes
  silver/gold, `svc_bi` only reads gold and ops. `make smoke` proves each is refused everything else.
- dbt builds into a temporary DuckDB file; a Python asset copies each table into Iceberg in one transaction
  (`BEGIN; DELETE; INSERT; COMMIT`).
- Write-audit-publish: `gold_staging` → `gold_audit` → `promote_gold`; a failing audit leaves `gold.*` on its previous snapshot.
- Fallbacks: `make up-lite` (same Dagster graph on local Parquet) and `python -m pipelines.run_local` (no Docker).
- Decision record: `docs/adr/0001-stack.md`; runbook with expected output: `infra/README.md`.

## 4. Data model

- Medallion: bronze (raw strings + provenance columns, append-only) → silver (typed, one fact per grain) → gold (one table group per BQ, plus DQ and ops tables).
- Star schema in silver: `fact_match` (one row per match), `fact_team_match` (two rows per match: one per team),
  `dim_team`, `dim_season`, `dim_referee`; `manager_events` from DS-02.
- Lineage: every bronze row carries `_source_id`, `_ingested_at`, `_run_id`, `_schema_version`; Dagster `run_id`
  links `ops.pipeline_runs`, Iceberg `$snapshots` and `results/run_meta.json`; dbt docs draws the SQL lineage.
- Grain, keys and columns of every table: `docs/data-model.md`.

## 5. Data quality

- Rules in three severities (`docs/dq-rules.md`): DQ-001..010 block the run before gold; DQ-1xx and DQ-2xx flag
  rows and carry on; DQ-301 quarantines a column (xG) for the seasons where it fails.
- Frozen run: 0 of 10 blocking rules violated; DQ-103 7,023 · DQ-104 86 · DQ-106 521 · DQ-201 137 flagged rows;
  DQ-301 quarantines xG in 7 seasons (2,660 matches, 2019-20..2025-26).
- xG: from 2019-20 every match has xG, but its correlation with goals and shots on target is near zero within a
  season, unlike 2018-19: the values are attached to the wrong matches. BQ-1 variant B and BQ-3's xG signal are dropped.
- The WAP gate was tested by planting a fault (dropping a staged table): `gold_audit` failed, `promote_gold` did
  not run, the gold snapshot id stayed the same.
- Every finding, its cause and its handling: `docs/dq-issues.md`.

## 6. Locked plan and deviations

- All parameters were fixed before any method ran on real data: `docs/analysis-plan.md` (also in each module's `Params` and in `results/run_meta.json`).
- In the student's own repository the plan commit carries the git tag `plan-locked`.
- Deviations after the tag: listed with date and reason in `docs/analysis-plan.md`, section "Deviations from the plan".

## 7. Verifying the methods

Three tiers, in order; tier 3 (real data) only after tiers 1 and 2 pass.

| Tier | What | Where |
|---|---|---|
| 1 | hand-calculated cases | `tests/analytics/test_*.py` |
| 2 | simulation: known truth, the method recovers it at its stated error rates; anti-leakage (changing the future does not change the present) | `tests/analytics/` |
| 3 | real data, compared with the reference numbers | `tests/test_real_data.py` |

- `make test` runs pytest and `dbt build --target ci` on invented samples, offline; CI runs the same command.
- Errors the tests caught are listed in `docs/analysis-plan.md` (deviations) when they changed a result.

## 8. BQ-1 · Matches anomalous on several dimensions at once

Question (verbatim): "Which individual matches are statistically anomalous across multiple performance dimensions simultaneously?"

- Method: per-match totals of both teams on four axes (goals, shots on target, fouls, cards); robust z within
  each season (median, 1.4826 × MAD); squared Mahalanobis distance d² around an MCD centre; p from χ²(4);
  Benjamini–Hochberg at q = 0.05 over all 9,880 matches.
- Changed from the team document: real column names; robust per-season z instead of pooled z (outliers mask
  themselves); Mahalanobis on MCD instead of per-axis IQR fences (correlation, "several at once"); multiple
  testing controlled; xG dropped (DQ-301), "shots" measured by shots on target.
- Result: 7 matches flagged; 2 extreme on ≥ 3 axes; one high on all three of goals, fouls and cards:
  Wigan 5–3 Blackburn (2007-12-15). The others are single- or two-axis extremes (e.g. 57 fouls in Arsenal 1–2 Leeds, 2001-08-21; 32 shots on target in Blackburn 2–0 West Brom, 2011-01-23).
- Per-season scaling matters: shots on target per match drop from 14.24 (2012-13) to 8.92 (2013-14) and stay
  near 9 after, probably a change of definition at the source (`docs/eda-findings.md`); pooled z would flag the old seasons wholesale.
- Variant B (with xG) is empty: with the mismatched xG it would flag six matches, all because of that xG.
- Limits: L-01 (d² has a heavier tail than χ²: 2.2 % of matches exceed the 0.99 quantile instead of 1 %, so the
  real FDR may exceed 5 %), L-08. A flagged match is a candidate to re-read in the match report, possibly a recording error.
- Gold: `gold.bq1_outliers_a`, `gold.bq1_outliers_b`, `gold.bq1_summary`. Figure: `results/fig/bq1_outliers.png`.

## 9. BQ-2 · Referees whose card rates differ from the league

Question (verbatim): "Do individual referees issue yellow and red cards at rates that differ significantly from the league group mean?"

- Method: Analysis of Means for rates per era (pre-VAR 2000-01..2018-19, VAR 2019-20..2025-26), yellow and red
  separately; expected count E = sum of the season league means over the referee's matches; ratio O/E against
  1; referees with ≥ 30 matches in the era; overdispersion φ from a season × referee fit; asymmetric limits from
  simulated quantiles (negative binomial), α = 0.05 per chart.
- Changed from the team document: compare with the expected count of the same seasons (card rates drift);
  funnel limits by E instead of one band; 11 referees with a single match left off the chart; overdispersion;
  "differs from the league level", not "biased" (referees are assigned different matches).
- Result: yellow cards before VAR: 40 of 61 referees on the chart, 3 strict (O/E 1.23, 1.15, 1.13), 5 lenient
  (0.71–0.87). VAR era: 25 of 41, 0 strict, 1 lenient (0.80). Red cards: nobody outside the limits in either era.
- Reading the red-card result: lack of power, not equal referees. E is only about 5–75 red cards per referee,
  the limits are very wide, and for the referees with the smallest E even zero red cards is inside them (L-09).
- Referees are not named in this report; names are in `results/bq2_referee_anom.csv` of your own run.
- Limits: L-02, L-09, L-11 (four charts at 5 % each: about 19 % chance of at least one false signal overall).
- Gold: `gold.bq2_referee_anom`, `gold.bq2_summary`. Figures: `results/fig/bq2_anom_pre_var.png`, `bq2_anom_var.png`.

## 10. BQ-3 · When a team's form shifted, and manager changes

Question (verbatim): "At what exact point in the season or multi-season arc did a team's performance structurally shift—and was that shift associated with a managerial change?"

- Method: two-sided tabular CUSUM on match goal difference per team-season; baseline μ0 from the team's previous
  Premier League season (≥ 30 matches), otherwise its first 10 matches; k = 0.5, h = 4.171 chosen by simulation
  for ARL0 = 200 matches; reset after an alarm; change point = match after the last zero.
- Manager events: in-season departures of a permanent manager from Wikipedia (DS-02), first per team-season;
  "coincides" = change point within ±3 matches; base rate from 5,000 permutations of the event position.
- Changed from the team document: no `ManagerStartDate` column exists, so a second source and a cross-check rule
  (DQ-201); CUSUM on each match instead of a rolling mean (which blurs the break); baseline taken before the
  monitored period; h simulated, not copied from a table for normal data; matches ordered by date (a team plays once a day).
- Result: 520 team-seasons (baseline from the previous season for 425, from the first 10 matches for 95);
  155 alarms (86 down, 69 up) in 24.0 % of team-seasons. With the match order shuffled inside each team-season
  the share is still 25.6 %: most alarms come from the level gap to the baseline, not from a break in time.
- Manager changes: 11 of 150 coincide with a change point (7.3 %); the permutation base rate is 5.1 % (95th
  percentile 8.0 %); p = 0.115. Change points do not line up with manager changes more often than chance.
- Limits: L-03 (sackings follow bad runs, so improvement afterwards may be regression to the mean), L-04, L-08.
- Gold: `gold.bq3_cusum_path`, `gold.bq3_alarms`, `gold.bq3_manager_vs_change`, `gold.bq3_summary`. Figure: `results/fig/bq3_cusum_example.png`.

## 11. BQ-4 · Home advantage and the fanless season

Question (verbatim): "Is home advantage a statistically real effect—and did it collapse to chance level during the 2020/21 COVID fanless season?"

- Method: Wald SPRT on home wins among decisive matches (draws removed); H0 p = 0.5 against H1 p = p1 = 0.622,
  the share of home wins among decisive matches 2000-01..2018-19; α = 0.05, β = 0.10; boundaries checked after
  each match date (the file's kickoff time is wrong from 2019-20, `docs/dq-issues.md`). One run per season and one for the fanless period 2020-06-17..2021-05-16 (crowd calendar,
  capped windows removed); the whole restricted window as a sensitivity run. OC and ASN by Wald and by 20,000 simulations.
- Changed from the team document: H1 p = 0.46 over all matches is below 0.5 only because of draws, so the test
  is on decisive matches; fanless matches by date, not `Attendance = 0` (wrong for 86 matches); Wald's SPRT is a
  frequentist test, not a Bayesian one; `Result` (H/D/A) instead of the missing FTR / HomeAdvantageIndex.
- Result: 22 of 26 seasons accept H1 (home advantage), fastest 2006-07 after 28 decisive matches, slowest
  2011-12 after 235. Four stop at H0: 2015-16 (after 19), 2020-21 (21), 2021-22 (71), 2024-25 (168).
- Stopping at H0 is not "no advantage": over the whole season only 2020-21 has p̂ below 0.5 (0.485); 2015-16
  has 0.575 (binomial p against 0.5 = 0.015). With p̂ as the true rate, 4.97 of the 25 seasons with crowds are
  expected to stop at H0 by type II error alone; 3 did.
- Fanless period: H0 after 142 decisive matches (match 178, 2020-11-22), p̂ = 0.497; including the capped
  windows gives the same decision. The 92 restart matches of 2019-20 alone reach no decision.
- Limits: L-05 (the 19 seasons used to estimate p1 are also tested: in-sample), L-06, L-10, L-11 (30 runs).
- Gold: `gold.bq4_sprt_runs`, `gold.bq4_home_table`, `gold.bq4_oc_asn`, `gold.bq4_summary`. Figures: `results/fig/bq4_home_share.png`, `bq4_sprt_paths.png`.

## 12. Limitations

All limitations, with the BQ they affect, the mitigation and what remains: `report/limitations.md` (L-01..L-11
plus the limits of the system as built). Each BQ chapter above cites its own.

## 13. Reproducibility

- Machine: Docker with ≥ 4 GB RAM and 8 GB disk; Python 3.13 only for the path without Docker.
- Clean machine: `make clean && make up && make smoke && make run ZENODO=<csv> && make parity && make test`; compare with the
  expected numbers in the project page's table "Số phải ra" and with `docs/data-freeze.md`.
- Frozen run: data SHA-256, Wikipedia revisions, bronze snapshot, gold snapshot ids and the Dagster `run_id`
  in `docs/data-freeze.md`; package versions in `results/run_meta.json`; image tags in `infra/README.md`.
- Demo script: `docs/demo.md`. Slides: `slides/slides.md`.
