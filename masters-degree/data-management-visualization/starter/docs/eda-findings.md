# EDA findings

Run: `python -m pipelines.reporting.eda` after `python -m pipelines.run_local` (run_id in `results/run_meta.json`).
Inputs: `silver.fact_match` (9,880 matches, 26 seasons), `silver.fact_team_match` (19,760 rows).
Outputs: `results/eda/*.csv`, figures `results/fig/eda_outcomes.png`, `eda_counts.png`, `eda_dispersion.png`, `eda_xg.png`.
No BQ method was run for this note. Numbers below are rounded from those files; the CSVs hold the rest.
Periods: pre-VAR 2000-01..2018-19 (7,220 matches); VAR 2019-20..2025-26 (2,660); VAR with crowds (2,188);
closed doors by the crowd calendar (387); fanless window = closed doors + capped (472).

## Results per season (`outcomes_by_season.csv`, `outcomes_by_period.csv`)

- Pre-VAR: home win 0.465, draw 0.252, away win 0.283; home wins among decisive matches 0.622.
- Pre-VAR seasons: home win share 0.413 (2015-16) to 0.508 (2009-10).
- VAR with crowds: home win 0.442, draw 0.240, away win 0.317; home among decisive 0.582.
- Closed doors: home win 0.393, draw 0.209, away win 0.398; home among decisive 0.497.
- 2020-21 is the only season with more away wins than home wins (153 against 144; shares 0.403 and 0.379).
- After 2020-21 the home share comes back but stays below the pre-VAR median in four of five seasons (0.408..0.484).

## Stable band of each metric (`stable_band.csv`, `counts_by_season.csv`)

Season means of the per-match total of both teams: min .. max (median), season at each end in the CSV.

| Metric | Pre-VAR, 19 seasons | VAR, 7 seasons |
|---|---|---|
| goals | 2.45 .. 2.82 (2.66) | 2.69 .. 3.28 (2.82) |
| shots | 21.48 .. 26.88 (24.45) | 24.18 .. 27.58 (25.26) |
| shots on target | 8.39 .. 14.67 (11.45) | 8.37 .. 9.87 (8.80) |
| fouls | 20.36 .. 26.92 (23.22) | 20.21 .. 22.09 (21.64) |
| corners | 10.26 .. 11.59 (11.04) | 10.00 .. 10.84 (10.30) |
| yellow cards | 2.71 .. 3.63 (3.14) | 2.87 .. 4.17 (3.59) |
| red cards | 0.103 .. 0.200 (0.161) | 0.074 .. 0.150 (0.118) |

- Goals: flat; one high season, 2023-24 (3.28, 0.35 above the next highest, 2024-25).
- Shots: 21.48..23.18 in 2000-01..2006-07; 24.18..27.58 every season from 2011-12.
- Shots on target: a step, not a drift: 14.24 in 2012-13, 8.92 in 2013-14, 8.37..9.87 in every season since.
  Shots rise across the same step (25.14 to 26.88); only shots on target fall. Cause: a change of definition or
  supplier in the file (hypothesis, not confirmed). Pre-VAR and VAR means of this metric are not comparable.
- Fouls: drift down from 26.92 (2000-01) to 20.36 (2011-12); 20.21..22.72 every season since 2011-12.
- Corners: slow drift down; median season 11.04 before VAR, 10.30 after.
- Yellow cards: 2.71..3.63 until 2021-22; 3.59, 4.17, 4.05, 3.75 in 2022-23..2025-26.
- Red cards: 0.14..0.20 until 2015-16; 0.074..0.150 from 2016-17, three seasons before VAR.
- Per-season 95 % intervals: `eda_counts.png` (mean +/- 1.96 se, `se` column in `counts_by_season.csv`).

## Poisson or overdispersed (`dispersion.csv`, `eda_dispersion.png`)

Variance / mean within a season, median over 26 seasons (min .. max). Pooled over all seasons is higher: drift between seasons adds variance.

| Metric | Match total | One team in a match |
|---|---|---|
| goals | 1.03 (0.84 .. 1.17) | 1.12 |
| shots | 1.29 (1.05 .. 1.42) | 2.19 |
| shots on target | 1.16 (0.97 .. 1.45) | 1.55 |
| fouls | 1.26 (1.05 .. 2.15) | 1.15 |
| corners | 1.14 (0.95 .. 1.38) | 1.65 |
| yellow cards | 1.11 (0.96 .. 1.30) | 0.96 |
| red cards | 1.07 (0.90 .. 1.26) | 1.00 |

- Goals: Poisson is a fair model for the match total (no season above 1.2).
- Yellow and red cards per match: mildly overdispersed (1.11, 1.07); the BQ-2 limits must carry phi, not assume Poisson.
- Shots, fouls, corners, shots on target: overdispersed (ratio above 1.2 in 73 %, 65 %, 35 %, 42 % of seasons).
- At team level shots (2.19) and corners (1.65) are far above 1: team strength differs; a per-team baseline is needed (BQ-3).
- Fouls 2000-01 and 2001-02 (1.88, 2.15) are the only seasons above 1.5 at match level.
- Pooled shots on target 1.63 against 1.16 within seasons: the 2013-14 step, not match-to-match noise.

## What changes around 2019-20 and 2020-21 (`counts_by_period.csv`)

Per-match means, pre-VAR / VAR with crowds / closed doors (standard error of the closed-doors mean in brackets).

- Yellow cards 3.154 / 3.753 / 2.827 (0.086): fewer cards without crowds; the VAR-era rise comes mainly from 2022-23 on.
- Red cards 0.157 / 0.116 / 0.116 (0.018): the fall predates VAR (2016-17); no closed-doors effect.
- Goals 2.666 / 2.900 / 2.700 (0.088): closed doors sit between the two eras.
- Shots 24.06 / 25.78 / 23.96 (0.28): fewer shots without crowds.
- Fouls 23.54 / 21.47 / 22.02 (0.26); corners 10.93 / 10.40 / 10.04 (0.18).
- Home wins among decisive matches 0.622 / 0.582 / 0.497: the largest closed-doors change in this EDA.
- VAR, empty grounds and the compressed 2020-21 calendar arrive together; the EDA cannot separate them.
- 2019-20 is also the first season of the broken xG (next section); 2013-14 is the shots-on-target step.

## xG availability and fit (`xg_by_season.csv`, `eda_xg.png`)

- No xG before 2018-19.
- 2018-19: 197 matches with xG for both teams, 1 with one side only; team-match coverage 0.52.
- 2018-19 fit: r(xG, goals) 0.558, r(xG, shots on target) 0.647 at team-match level; 0.443 and 0.470 on match totals.
- 2019-20..2025-26: coverage 1.00 every season.
- 2019-20..2025-26 fit: r(xG, goals) 0.009..0.090, r(xG, shots on target) 0.002..0.068 at team-match level;
  match totals -0.031..0.068 and -0.022..0.114.
- 2019-20..2025-26: 162..311 distinct (xG home, xG away) pairs per season of 380 matches: pairs repeat across matches.
- Verdict: DQ-301 quarantines xG in all seven VAR seasons; 2018-19 is plausible but below 95 % coverage. No season is usable.
- Consequence: BQ-1 variant B and BQ-3 xG difference have no season to run on; "high xG" is measured with shots on target.

## What the plan takes from this

- Standardise within season (BQ-1) and baseline per team from its previous season (BQ-3): every count drifts or steps.
- BQ-1 shots on target: the 2013-14 step is absorbed by per-season robust z; never pool raw values across 2013-14.
- BQ-2: split eras and carry phi; red cards near Poisson, so their limits are wide (expected count per referee is small).
- BQ-4: p1 from 2000-01..2018-19 (0.622); the closed-doors drop to 0.497 is what the SPRT has to confirm or not.
- xG stays out of every BQ until a second source passes DQ-301 (docs/dq-issues.md).
