# EPL monitoring starter: four business questions on the Zenodo match dataset

Starter code for the IT5425 project "sport monitoring" on Premier League matches 2000-01..2025-26.
It answers four business questions with four methods and runs on one laptop before the lakehouse exists.
How each step is built and why: the project's build page
(https://vudat081299.github.io/masters-degree/data-management-visualization/sports-monitoring-build.html).

| Question | Method | Module |
|---|---|---|
| BQ-1 Which matches are unusual on several dimensions at once? | robust z per season + MCD Mahalanobis + Benjamini-Hochberg | `pipelines/analytics/outliers.py` |
| BQ-2 Do referees give cards at rates different from the league average? | ANOM for rates, per era, overdispersion-adjusted | `pipelines/analytics/anom.py` |
| BQ-3 When did a team's form shift, and does it line up with a manager change? | two-sided tabular CUSUM + permutation base rate | `pipelines/analytics/cusum.py` |
| BQ-4 Is home advantage real, and did it fall to 50-50 without crowds? | Wald SPRT on home wins among decisive matches | `pipelines/analytics/sprt.py` |

## Run

    python3 -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    python -m pipelines.run_local                       # whole batch, about 35 s after the first download
    python -m pytest                                    # offline; real-data checks run once data/ exists

The first run downloads the Zenodo CSV (4.5 MB, SHA-256 checked) and 26 Wikipedia pages (one every 2 s,
cached in `data/cache/`). `--from-file EPL.csv` uses a CSV you downloaded by hand; `--offline` uses only
what is already on disk. Every module also runs alone, e.g. `python -m pipelines.analytics.sprt`.

Outputs (all gitignored): `data/bronze|silver|gold/*.parquet`, `data/epl_local.duckdb` (one schema per
layer), `results/*.csv`, `results/fig/*.png`, `results/timings.csv`, `results/run_meta.json`.

## Layout

    pipelines/common/      paths, polite HTTP client, season ids + crowd calendar, team names, Parquet/DuckDB IO
    pipelines/ingestion/   zenodo_matches.py (DS-01), wiki_managers.py (DS-02)       -> bronze
    pipelines/transform/   silver.py, managers.py, quality.py (DQ rules, WAP gate)   -> silver, gold.dq_*
    pipelines/analytics/   outliers.py, anom.py, cusum.py, sprt.py                   -> gold.bq*
    pipelines/reporting/   figures.py (PNG; Superset replaces it later)
    pipelines/run_local.py the whole batch in asset order
    tests/                 ingestion/, transform/, analytics/ (hand-calculated, simulation, anti-leakage), test_real_data.py
    samples/               self-made fixtures only (make_samples.py writes zenodo_mini.csv); never real rows
    docs/                  data-card.md, dq-rules.md, limitations.md

Rules kept from the team architecture: compute functions are pure (DataFrame + params in, DataFrame out,
no file IO, no plotting); bronze keeps every raw column plus `_source_id`, `_ingested_at`, `_run_id`,
`_schema_version`; missing xG stays NULL, never 0; baselines use only matches before the monitored ones
(`tests/analytics/test_cusum.py`); an `error` DQ rule stops the run before any gold table.

## From local folders to the lakehouse

| Here | Later in the stack |
|---|---|
| `data/bronze/zenodo_matches_raw.parquet` | Dagster asset `bronze_zenodo_matches` -> Iceberg `bronze.zenodo_matches_raw` |
| `data/bronze/wiki_manager_changes.parquet` | asset `bronze_wiki_manager_changes`, partitioned by season |
| `transform/silver.py` | dbt `stg_zenodo_matches` -> `silver.fact_match`, `silver.fact_team_match` (UNION ALL home/away) |
| `transform/managers.py` | dbt `silver.manager_events` + singular test DQ-201 |
| `transform/quality.py` | dbt tests on `gold_staging.*` (`severity: error` = DQ-0xx, `warn` = DQ-1xx/2xx; DQ-301 = a season-level check whose failing seasons the BQ models filter out); promote to `gold.*` only when all errors pass |
| `analytics/*.py` | Python assets `gold_match_outliers`, `gold_referee_anom`, `gold_team_cusum`, `gold_home_advantage_sprt` reading `silver.*` through DuckDB `:memory:` |
| `data/epl_local.duckdb` | read-only serving cache for Superset (`svc_bi`) |
| `reporting/figures.py` | Superset product dashboard, one panel per BQ |
| `results/timings.csv` | `ops.pipeline_runs` |

Each module's `main()` is the CLI; a Dagster asset calls the same pure function with the table it gets
from Iceberg, so the code is shared between the CLI and the orchestrator.

## Locked analysis plan

All defaults sit in the `Params` dataclass of each analytics module and are written to
`results/run_meta.json`. Change one only with a written reason, before rerunning.

BQ-1 · per-match totals of both teams: goals, shots on target, fouls, cards (yellow + red); variant B adds
total xG on the seasons whose xG passes DQ-301 (plausible and >= 95 % present): none in the Zenodo file, so
variant B is empty (docs/limitations.md L-08). Robust z within each season
(median, 1.4826 MAD). MCD location and scatter (support (n+p+1)/2, 200 starts, one reweighting step at the
chi2 0.975 quantile), squared Mahalanobis d2, p from chi2(p), Benjamini-Hochberg q = 0.05 over all matches
of the variant (approximate: d2 has a heavier tail than chi2, see L-01). An axis is extreme at abs(z) >= 2;
"multi-axis" = flagged and extreme on >= 3 axes.

BQ-2 · eras pre-VAR 2000-01..2018-19 and VAR 2019-20..2025-26; yellows and reds per match, separately.
Expected count = sum of season league means over the referee's matches; ratio O/E against centre 1.
Referees with >= 30 matches in the era. phi = Pearson chi2/df of a season x referee fit. Verdict on
asymmetric limits: simulated quantiles of O/E under H0 (negative binomial, var = phi * mean), one tail
probability per referee chosen for an overall alpha of 0.05. The symmetric form 1 +/- h sqrt(phi/E)
sqrt(1 - E/E_total) (h simulated, Sidak value reported) is kept for comparison; for red cards it goes below 0.

BQ-3 · signal = goal difference (all seasons) and xG difference (seasons passing DQ-301: none, so skipped).
mu0 = the team's mean in the previous PL season (>= 30 values), otherwise the first 10 matches and monitoring
from match 11; sigma0 = pooled within-team SD of the previous season (first 10 rounds only in the first
season of the data, where every team starts monitoring at match 11). Two-sided tabular CUSUM, k = 0.5, h for ARL0 = 200 matches,
reset after an alarm, change point = match after the last zero. Manager events = Wikipedia in-season
departures of a permanent manager, first per team-season; event match = first match after the vacancy.
"Coincides" = change point within +/- 3 matches; base rate by 5,000 permutations of the event position.

BQ-4 · decisive matches only; H0 p = 0.5, H1 p = share of home wins among decisive matches 2000-01..2018-19;
alpha 0.05, beta 0.10; boundaries checked after each kickoff slot. Runs: each season; the closed-doors period
2020-06-17..2021-05-16 without the capped windows; the whole restricted window as a sensitivity. OC/ASN by
20,000 simulations next to Wald's formulas. Each run also reports its full-run p_hat, a binomial test against
0.5 and OC(p_hat): an H0 stop is "fits 0.5 better than p1 so far", not "no home advantage".

## Data and licences

- DS-01 Zenodo record 22055597 (CC BY-NC 4.0). DS-02 Wikipedia season articles (CC BY-SA 4.0).
  Details, the crowd calendar and its sources: `docs/data-card.md`.
- Never commit `data/` or `results/`. `samples/` holds only invented rows.
