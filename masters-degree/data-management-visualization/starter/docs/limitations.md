# Limitations

- L-01 · BQ-1 uses chi2 p-values on count data: d2 has heavier tails than chi2 (2.2 % of matches above the
  0.99 quantile instead of 1 %), so the p-values are too small and Benjamini-Hochberg does not hold the FDR
  at 0.05. Flagged matches are candidates to check in a match report, not proven anomalies. Some flags may be
  recording errors.
- L-02 · BQ-2 compares referees with the season average but not with the matches they were given;
  senior referees take more high-stakes matches. "Strict" means "more cards than the league average
  in the same seasons", not "harsher for the same match".
- L-03 · BQ-3 change points are associations with manager departures. Managers are usually sacked
  after a run of bad results, so a decline before the event is expected, and a later improvement can be
  regression to the mean.
- L-04 · BQ-3 manager dates come from Wikipedia (edited by volunteers); the revision id of each page is
  kept so the run can be repeated on the same text.
- L-05 · BQ-4 tests the share of home wins among decisive matches; it ignores goal margins and draws.
  p1 is estimated from 2000-01..2018-19, so runs on those seasons are in-sample.
- L-06 · A capped date (December 2020, May 2021) allowed crowds only in some places; matches in those
  windows are excluded from the strict fanless run and included in the sensitivity run.
- L-07 · Attendance in the file is unreliable (DQ-104, DQ-106) and is used by no question.
- L-08 · xG in the file is present from 2019-20 but does not belong to its match (DQ-301: corr with goals
  ~ 0 against 0.56 in 2018-19). BQ-1 variant B and BQ-3 xGD are dropped; the question's "xG cao" part is
  answered with shots on target. A second xG source would bring them back (add it as a new source).
- L-09 · BQ-2 red cards: about 5-75 expected per referee before VAR, 6-24 with VAR, so the limits are wide (at E = 10 a referee must
  be below 0.16 or above 2.15 times the league rate). "Nobody outside" means the chart cannot tell, not that
  referees agree. For a few referees with the smallest E, zero red cards is still inside: "lenient" cannot be
  detected for them at all.
- L-10 · BQ-4 accepting H0 means the early matches of a run fit 0.5 better than p1, not "no home advantage":
  with each season's own full-season p_hat, about 5 of the 25 seasons with crowds are expected to end in H0 by
  type II error alone (3 did). 2015-16 stopped at H0 after 19 decisive matches, yet its full season gives
  p_hat 0.575, binomial p 0.015 against 0.5.
- L-11 · Multiplicity at family level: BQ-2 draws four charts at alpha 0.05 each, BQ-1 runs one BH family
  per variant, BQ-4 runs 30 SPRTs. Each error rate holds within its chart, family or run, not across the whole project.
