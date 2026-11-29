# Limitations

- L-01 · BQ-1 uses chi2 p-values on count data: d2 has heavier tails than chi2, so flagged matches are
  candidates to check in a match report, not proven anomalies. Some flags may be recording errors.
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
