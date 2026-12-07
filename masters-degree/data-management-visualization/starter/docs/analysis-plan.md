# Analysis plan (locked)

Written after `docs/eda-findings.md`, before any BQ method runs on the real data.
Lock: commit this file, then tag that commit `plan-locked` in your own project repo (`git tag plan-locked && git push --tags`).
This starter lives inside a larger repo that does not tag; the tag belongs to the student's repo.
Data version: `docs/data-freeze.md` (freeze date, Zenodo SHA-256, Wikipedia revision ids, Bronze snapshot).
Source of truth for every value below: the `Params` dataclass of each module, written to `results/run_meta.json` on each run.
`README.md` "Locked analysis plan" and the build page's `plan` table say the same thing in prose (checked below).

## Hypotheses

- BQ-1 · H0: a match's per-match totals come from the same joint distribution as the other matches of its season.
- BQ-2 · H0: a referee's cards O/E = 1 (league rate of the same seasons), with extra-Poisson variance phi.
- BQ-3 · H0 (alarm): a team's goal difference keeps the mean of its baseline (mu0, sigma0) through the season.
- BQ-3 · H0 (association): change points fall independently of manager departures.
- BQ-4 · H0: P(home win | decisive) = 0.5. H1: P(home win | decisive) = p1, the 2000-01..2018-19 level.

## Locked parameters

| BQ | Item | Value | Where |
|---|---|---|---|
| BQ-1 | dimensions, variant A | per-match totals of both teams: goals, shots on target, fouls, cards (yellow + red) | `outliers.DIMS_A` |
| BQ-1 | dimensions, variant B | A + total xG, only on seasons passing DQ-301 (none in this file) | `outliers.DIMS_B` |
| BQ-1 | scaling | robust z within season: median, 1.4826 x MAD | `outliers.robust_z` |
| BQ-1 | MCD | support (n + D + 1)/2, 200 random starts, one reweighting step at chi2 0.975 | `mcd_starts`, `mcd_reweight_q` |
| BQ-1 | flag | Benjamini-Hochberg q = 0.05 over all matches of the variant; p from chi2(D) (approximate, L-01) | `fdr_q` |
| BQ-1 | extreme axis, multi-axis | abs(z) >= 2; multi-axis = flagged and extreme on >= 3 axes | `axis_z`, `multi_axis_min` |
| BQ-1 | seed | 20260101 | `seed` |
| BQ-2 | eras | pre-VAR 2000-01..2018-19, VAR 2019-20..2025-26; yellow and red cards separately | `calendar.era` |
| BQ-2 | expected count | sum of season league means over the referee's matches; centre O/E = 1 | `anom.standardise` |
| BQ-2 | referees on the chart | >= 30 matches in the era | `min_matches` |
| BQ-2 | overdispersion | phi = Pearson chi2 / df of the season x referee fit | `anom.dispersion` |
| BQ-2 | limits | simulated quantiles of O/E under H0 (negative binomial, var = phi x mean), asymmetric; overall alpha = 0.05 per chart | `alpha` |
| BQ-2 | simulations, seed | 20,000; 20260102 | `n_sim`, `seed` |
| BQ-2 | comparison only | symmetric 1 +/- h sqrt(phi/E) sqrt(1 - E/E_total), h simulated, Sidak value reported | `anom.sidak_h` |
| BQ-3 | signal | goal difference, all seasons; xG difference only on seasons passing DQ-301 (none) | `cusum.SIGNALS` |
| BQ-3 | baseline mu0 | team mean of its previous PL season (>= 30 values); else first 10 matches, monitoring from match 11 | `min_prev`, `n_first` |
| BQ-3 | sigma0 | pooled within-team SD of the previous season; first 10 rounds in the first season of the data | `cusum.py` (code) |
| BQ-3 | CUSUM | two-sided tabular, k = 0.5, h for ARL0 = 200 matches (10,000 runs per trial h), reset after alarm | `k`, `arl0`, `arl_runs` |
| BQ-3 | change point | match after the last zero of the alarming side | `cusum.cusum_path` |
| BQ-3 | manager event | Wikipedia in-season departure of a permanent manager, first per team-season; event = first match after the vacancy | `managers.py` |
| BQ-3 | coincides | change point within +/- 3 matches; base rate by 5,000 permutations of the event position; seed 20260103 | `window`, `n_perm`, `seed` |
| BQ-4 | data | decisive matches only (draws dropped), date order (one look per match date) | `sprt.py` |
| BQ-4 | hypotheses | p0 = 0.5; p1 = share of home wins among decisive matches 2000-01..2018-19 | `p0`, `p1_from`, `p1_to` |
| BQ-4 | errors | alpha = 0.05, beta = 0.10; boundaries checked after each match date | `alpha`, `beta` |
| BQ-4 | runs | each season; closed doors 2020-06-17..2021-05-16 without capped windows; whole restricted window as sensitivity | `sprt.py` |
| BQ-4 | per run | full-run p_hat, binomial test against 0.5, OC(p_hat) | `sprt.py` |
| BQ-4 | OC, ASN | Wald formulas + 20,000 simulations per p, p = 0.40..0.70 step 0.025; seed 20260104 | `n_sim`, `seed`; grid in code |
| all | xG gate | DQ-301: corr(xG, goals) and corr(xG, shots on target) >= 0.3 and xG on >= 95 % of team-matches | `quality.XG_MIN_R`, `XG_MIN_COVERAGE` |
| all | crowd calendar | closed doors / capped windows by date (`docs/data-card.md`), never by Attendance | `calendar.crowd_regime` |

Agreement check (Params, `results/run_meta.json`, README, build page `plan`): all values agree.
Rows marked "code" or "grid in code" are fixed in the module, not in `Params`, so they do not appear in `run_meta.json`.

## What counts as a finding

- BQ-1: a match flagged by BH (q = 0.05) and extreme on >= 3 axes. It is a candidate to check in a match report, not a proven anomaly.
- BQ-2: a referee with O/E outside the adjusted limits of one chart (era x card type). Above = strict, below = lenient.
- BQ-2: "nobody outside" on red cards is a lack of power, not agreement (L-09); report `lenient_detectable`.
- BQ-3: an alarm is C+ or C- above h; its change point is the reported date.
- BQ-3: the manager association is a finding only if the coincidence share is above the permutation 95th percentile (p < 0.05).
- BQ-4: H1 = home advantage at the p1 level; H0 = "fits 0.5 better than p1 so far", never "no home advantage" (L-10).
- BQ-4: the fanless answer is the strict closed-doors run; the sensitivity run must agree, or both are reported.
- Every conclusion sentence is labelled observation (measured) or hypothesis (explanation not tested).

## Multiple testing

- BQ-1: one BH family per variant, over all matches of that variant.
- BQ-2: per-referee tail probability chosen so each chart has overall alpha 0.05; four charts, no correction across them.
- BQ-3: ARL0 = 200 fixes the false-alarm rate per team stream; the permutation test is one test over all events.
- BQ-4: 30 SPRT runs (26 seasons + 4 fanless runs), each at alpha 0.05 / beta 0.10; all reported, none dropped.
- Across BQs: no project-wide correction; each error rate holds within its chart, family or run (L-11).
- No parameter is tuned on the real data; a second analysis choice is reported next to the locked one, never instead of it.

## Order of work

- Tier 1 (hand-calculated) and tier 2 (simulation with a known answer) tests run first: `tests/analytics/`, `make test`.
- Tier 3 (real data: `python -m pipelines.run_local`, Dagster assets `gold_bq1`..`gold_bq4`) runs only after tiers 1 and 2 pass.
- A method whose tier 1 or 2 test fails is not run on real data until the test passes; the fix goes in Deviations.

## Deviations from the plan

One line per change after the `plan-locked` tag: date, change, reason. Empty = the run follows the plan above.

| Date | Change | Reason |
|---|---|---|
| 2026-12-07 | BQ-4: boundaries checked once per match date, not per kickoff slot | the file's Time belongs to other matches from 2019-20 (`docs/dq-issues.md`); decisions of all 30 runs unchanged, stop points move |
