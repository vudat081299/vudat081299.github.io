---
marp: true
paginate: true
title: Premier League 2000-26 — four questions on a lakehouse
---

<!-- Marp deck: `npx @marp-team/marp-cli slides/slides.md --html --allow-local-files` after `make run`
     (figures come from results/fig/, which only exists after a run). One BQ = one question, one figure, one conclusion.
     Speaker notes are the HTML comments under each slide; timings in docs/demo.md. -->

# Which anomalies, breaks and biases shaped the Premier League, 2000-01..2025-26?

- 26 seasons · 9,880 matches · audit of what happened, not a forecast
- Act 1 baseline · Act 2 matches and referees off the baseline · Act 3 breaks over time · Act 4 two shocks: VAR and empty stadiums

<!-- Every conclusion is an observation, never a causal claim. Four questions from the team's product members, verbatim. -->

---

# Data: two sources, three large defects

| | Source | Pin |
|---|---|---|
| DS-01 | Zenodo 22055597 match CSV (85 columns) | v1.1.0 + SHA-256 |
| DS-02 | Wikipedia "Managerial changes", 26 seasons | revision id per page |

- xG does not belong to its match from 2019-20 → quarantined (DQ-301)
- Attendance is wrong for 86 closed-doors matches → crowd status by date (DQ-104)
- The planning document names columns the file does not have (FTHG, HY, xGH)

<!-- DS-02 exists only because BQ-3 needs vacancy dates. Raw data is never committed (CC BY-NC). -->

---

# Lakehouse — and why, for 4.5 MB

MinIO + Iceberg + Polaris (PostgreSQL) → dbt-duckdb → Dagster → Superset, Docker Compose, one laptop

- Versioned tables (snapshots), lineage, least privilege, a quality gate: what the course assesses
- Three principals: `svc_ingest` appends bronze · `svc_transform` writes silver/gold · `svc_bi` reads gold only
- Same graph without the stack: `make up-lite`, `python -m pipelines.run_local`

<!-- make smoke proves every principal is refused everything else (svc_bi reading bronze → 403). -->

---

# Data governance: WAP gate, lineage, data health

- `gold_staging` → `gold_audit` → `promote_gold`: a planted fault leaves `gold.*` on its old snapshot
- Blocking rules DQ-001..010: 0 violations · flags DQ-1xx/2xx carry on · DQ-301 quarantines one column
- Every row: `_source_id`, `_ingested_at`, `_run_id`, `_schema_version` → `ops.pipeline_runs`, Iceberg `$snapshots`
- Dashboard "EPL data health": DQ violations, xG check, ingest counts, pipeline runs

---

# Act 1 · The baseline of the league

![w:900](../results/fig/eda_outcomes.png)

<!-- Home win / draw / away win share per season; card and foul rates per era; counts are overdispersed
     (variance/mean > 1), which BQ-2 has to account for. Numbers: docs/eda-findings.md. -->

---

# Act 2 · BQ-1: one match is extreme on goals, fouls and cards at once

![w:900](../results/fig/bq1_outliers.png)

- 7 of 9,880 matches flagged (robust z per season, MCD Mahalanobis, Benjamini–Hochberg q = 0.05)
- Only Wigan 5–3 Blackburn (2007-12-15) is high on all three
- Candidates to re-read, not proven anomalies (χ² tail is too light: L-01)

---

# Act 2 · BQ-2: before VAR, 3 referees above and 5 below the league's yellow-card level

![w:900](../results/fig/bq2_anom_pre_var.png)

- O/E against expected cards of the same seasons; funnel limits from simulation (overdispersion)
- VAR era: 0 strict, 1 lenient · red cards: nobody outside — too few cards to tell (L-09)
- "Differs from the league level", not "biased"

---

# Act 3 · BQ-3: form breaks do not follow manager changes more than chance

![w:900](../results/fig/bq3_cusum_example.png)

- CUSUM on goal difference: 155 alarms in 520 team-seasons
- 11 of 150 in-season manager changes within ±3 matches of a change point (7.3 %) vs 5.1 % by permutation, p = 0.115
- Sackings follow bad runs: improvement afterwards may be regression to the mean (L-03)

---

# Act 4 · BQ-4: home advantage is real; without crowds it fell to about 50-50

![w:900](../results/fig/bq4_sprt_paths.png)

- SPRT on decisive matches, H0 p = 0.5 vs H1 p = 0.622: 22 of 26 seasons accept H1
- Fanless 2020-21 period: H0 after 142 decisive matches, p̂ = 0.497
- Stopping at H0 ≠ no advantage: 3 seasons with crowds did, 4.97 expected by chance (L-10)

---

# Limitations

- L-01 BQ-1 p-values approximate · L-02 referees assigned different matches · L-03 association, not cause
- L-04 Wikipedia dates, old seasons may be incomplete · L-08 no usable xG
- L-11 many tests: each error rate holds only inside its chart or run
- System: see `report/limitations.md`

---

# Demo

1. `make smoke` — services and least privilege
2. Dagster: one run of `epl_batch`, the WAP gate
3. Superset: "EPL product: four questions" and "EPL data health"

<!-- Live, with a recorded fallback video. Script and timings: docs/demo.md. -->
