# Limitations

Rows L-01..L-11 follow the build page's limits table; `docs/limitations.md` is the short form kept with the code.
Each BQ chapter cites its rows next to its conclusion.
Numbers come from the run in `results/run_meta.json` (`results/bq*_summary.csv`, `results/bq*_*.csv`).

## Limits of the method and the data

### L-01 · BQ-1 · p-values from chi2 on count data

- Limit: d2 has a heavier tail than chi2 (2.2 % of matches above the chi2 0.99 quantile instead of 1 %), so p is too small and BH does not hold the FDR at exactly 5 %.
- Limit: a flagged match is a candidate; it may be a recording error.
- Mitigation: the summary reports `share_d2_above_chi2_q99`; flags are checked against a match report before any claim.
- Residual: the true FDR of the 7 flagged matches is unknown and above 5 %.

### L-02 · BQ-2 · season average, not the matches assigned

- Limit: referees are compared with the season average, not with the kind of match they were given.
- Limit: "strict" means more cards than the league in the same seasons, not harsher in the same match.
- Mitigation: expected count from the season means of the referee's own seasons; eras split.
- Residual: referees given high-stakes matches can look strict for that reason alone.

### L-03 · BQ-3 · change points are associations

- Limit: a change point near a manager change is an association; sackings follow bad runs, and a later rise can be regression to the mean.
- Mitigation: permutation base rate for "coincides"; declines before the event and rises after are counted separately.
- Residual: no causal claim about managers; this run: 11 of 150 departures coincide, permutation p 0.11.

### L-04 · BQ-3 · manager dates from Wikipedia

- Limit: dates come from volunteer-edited pages; the revision of each page is kept.
- Limit: older seasons may be incomplete (2005-06 has 3 rows); not checked against a second source.
- Mitigation: revision ids in `data/bronze/manifest_wiki.csv`; DQ-201 cross-check with the Zenodo manager columns.
- Residual: missing events lower the number of manager changes and the power of the BQ-3 association test.

### L-05 · BQ-4 · decisive matches only; p1 in-sample

- Limit: only the home-win share among decisive matches is tested; goal margins and draws are ignored.
- Limit: p1 is estimated from 2000-01..2018-19, so the runs on those 19 seasons are in-sample.
- Mitigation: the out-of-sample test is 2019-20 onward and the fanless runs; each run also reports p_hat and a binomial test.
- Residual: an H1 verdict on 2000-01..2018-19 is partly guaranteed by construction.

### L-06 · BQ-4 · capped windows

- Limit: in the capped windows (December 2020, May 2021) crowds were allowed only in some places; which match had fans is not known.
- Mitigation: capped dates are excluded from the main fanless run and kept in the sensitivity run.
- Residual: this run's two runs agree (H0 in both; p_hat 0.497 strict, 0.507 with capped dates); a match-level crowd source would remove the doubt.

### L-07 · Data · Attendance unreliable

- Limit: the Attendance column is unreliable (DQ-104: 86 closed-doors matches with a crowd; DQ-106: 521 copied values); no BQ uses it.
- Limit: Wikipedia states about 35 matches of 2020-21 with spectators (build page; not re-checked here); the file has 23 with Attendance > 0, all in the capped windows.
- Mitigation: crowd status from the date calendar (`docs/data-card.md`).
- Residual: no BQ can use crowd size; fanless is a date window, not a per-match fact.

### L-08 · BQ-1, BQ-3 · xG unusable

- Limit: from 2019-20 the file's xG does not belong to its match (DQ-301); 2018-19 is plausible but covers about half the season.
- Mitigation: variant B of BQ-1 and the xG difference of BQ-3 are dropped; "high xG" is measured with shots on target.
- Residual: no xG-based answer; a second xG source would bring it back, added as a new source (add-a-BQ recipe).

### L-09 · BQ-2 · red cards: wide limits

- Limit: expected red cards per referee are small (E 4.6..75.3 before VAR, 5.9..23.9 with VAR), so the limits are wide.
- Limit: "nobody outside" is lack of power, not referees agreeing; for the referees with the smallest E, zero red cards is still inside.
- Mitigation: `lenient_detectable` reported per chart (36 of 40 referees before VAR, 21 of 25 with VAR).
- Residual: red-card leniency cannot be detected for the remaining referees; this run has no referee outside either red-card chart.

### L-10 · BQ-4 · H0 is not "no advantage"

- Limit: stopping at H0 means the early part of the run fits 0.5 better than p1, not that home advantage is gone.
- Limit: about 5 of the 25 seasons with crowds are expected to stop at H0 by type II error alone.
- Mitigation: each run reports full-run p_hat, a binomial test against 0.5 and OC(p_hat).
- Residual: this run: 3 of 25 seasons with crowds stopped at H0 (expected 4.97); 2015-16 stopped at H0 after 19 decisive matches with full-season p_hat 0.575, binomial p 0.015.

### L-11 · all BQs · multiplicity at family level

- Limit: error rates hold per chart, family or run: BQ-2 four charts, BQ-1 one BH family per variant, BQ-4 30 SPRT runs.
- Mitigation: every chart, family and run is reported, none dropped; the plan fixes them before the real run (`docs/analysis-plan.md`).
- Residual: across the whole project at least one false signal is likely; no project-wide correction is applied.

## Limits of the system as built

- S-01 · Resolved: Dagster run storage and Superset metadata live in PostgreSQL (`infra/postgres/init.sh`, one database and login each); only `make up-lite` keeps SQLite.
- S-02 · Streaming (Phase 2) is optional, under the compose profile `streaming` (`infra/README.md`, "Luồng"): Kafka (KRaft, one node) and one Spark Structured Streaming job write `bronze.match_events` and a running league table `gold.match_live` through Polaris as `svc_stream`; `make smoke-stream` checks its least privilege, no double count after a second replay, and the 2020-21 final table against the file. The graded numbers come from the batch run.
  Limits: no live source, a script replays one season of the landed file date by date; one Kafka node, no replication; DLQ writes are at least once; `position` has no head-to-head tie-break; `bronze.match_events` grows one small file per micro-batch and is never compacted; batch principals' namespace grants (`svc_ingest` on `bronze`, `svc_transform` on `gold`) still cover the two stream tables; ~1.3 GB more RAM.
- S-03 · Partly resolved: asset `iceberg_maintenance` compacts, expires (keep the newest 4) and deletes orphan files for silver, gold_staging, gold and ops (`ops.iceberg_maintenance`).
  Residual: compaction is whole-table, no sort; bronze and quarantine are never trimmed (append-only lineage, grows by one snapshot per load).
- S-04 · Resolved: `make up-lite` starts a read-only Superset on `data/epl_local.duckdb` with the same two dashboards.
- S-05 · Resolved: `make parity` compares every `gold.*` table of the lakehouse with `run_local` (21/21 match, floats at rtol 1e-9).
- S-06 · Polaris `TABLE_WRITE_DATA` does not separate append from modify: bronze being append-only rests on the ingestion code and on withholding `TABLE_DROP`, not on the grant.
