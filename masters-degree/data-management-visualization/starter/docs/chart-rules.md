# Chart rules

Rules for every panel of the two Superset dashboards (`epl-product`, `epl-data-health`) and every figure in the report.
Panels are lines in `CHARTS` of `infra/superset/register.py`; a panel made in the Superset UI is dropped by the next `make run`.
Limits, thresholds and verdicts are computed in gold; a chart only selects and draws them.

## Rules

- C-01 · Title states the answer, not the variable: "Only 2020-21 had fewer home wins than away wins", not "SPRT result".
- C-02 · The answer says only what the method can say: an SPRT H0 is "fits 0.5 better than p1", never "no home advantage".
- C-03 · Numbers in a title come from the frozen run (`docs/data-freeze.md`); a new run that changes them changes the title.
- C-04 · Source line under each panel: dataset, licence, run_id. Product: "Zenodo 22055597 v1.1.0 (CC BY-NC 4.0)"; BQ-3 adds "Wikipedia (CC BY-SA 4.0), revisions in manifest_wiki.csv".
- C-05 · Uncertainty line under each panel: what the limits, band or p-value mean and their error rate, plus the L-xx it rests on.
- C-06 · Labels, not colour alone: every series and every verdict is named in text (direct label, value label or a verdict column). A legend alone does not count.
- C-07 · Centre line, limits and thresholds are drawn and labelled (O/E = 1, 0.5 and p1, h).
- C-08 · Axes start at a meaningful value and state the unit (per match, share of decisive matches, O/E).
- C-09 · Real or simulated, said on the panel: "Real data, run <run_id>" or "Simulated, seed <n>" (OC/ASN, permutation nulls).
- C-10 · No referee or manager names on any panel or figure: referees by letter, BQ-3 by team; Zenodo manager columns never shown.
- C-11 · Data Health panels state what is measured and the run_id; C-01 applies to the product dashboard.

Where the lines go: the chart `description` or one Markdown cell per BQ row of the dashboard.
`register.py` today builds rows of charts only (`layout()` adds no Markdown cell, sets no description), so C-04, C-05 and C-09 have no place yet.

## Check of the current CHARTS

Answer titles below are examples from this run (`results/bq*_summary.csv`, `results/bq4_sprt_runs.csv`); they change with the frozen run.

| Panel (current title, shortened) | Follows | Needs |
|---|---|---|
| BQ-1 flagged matches, variant A | C-06 (`pattern` column in text), C-07 n/a, C-10 (teams only) | C-01 e.g. "7 of 9,880 matches flagged; 2 unusual on 3+ axes"; C-04; C-05 (p from chi2 is approximate, L-01); C-09 |
| BQ-2 yellow cards before VAR: O/E per referee | C-07 (limits drawn), C-10 (no name column) | C-01 e.g. "Before VAR, 3 referees above the limits for yellow cards, 5 below"; C-06 (O/E and the two limits told apart by colour and legend only); C-04; C-05 (alpha 0.05 per chart, phi-adjusted); C-09 |
| BQ-2 referees outside the limits per era and card type | C-06 (counts as text), C-10 | C-01 e.g. "No referee is outside the red-card limits in either era"; C-05 (red cards: lack of power, L-09); C-04; C-09 |
| BQ-3 manager changes within a CUSUM alarm window vs null | C-07 (null mean and 95th percentile drawn), C-10 | C-01 e.g. "11 of 150 manager departures sit near a change point; within chance (p 0.11)"; C-06 (three series by colour + legend; values shown but not their names); C-04 incl. Wikipedia; C-05 (association, not cause, L-03); C-09 (null is simulated, seed 20260103) |
| BQ-3 CUSUM alarms by team and date | C-06 (`near_manager_change` as text), C-10 (team, no manager) | C-01 e.g. "155 alarms in 520 team-seasons"; C-04 incl. Wikipedia; C-05 (ARL0 = 200 matches, L-03, L-04); C-09 |
| BQ-4 home wins among decisive matches | C-06 (one series) | C-01 e.g. "Home teams won most decisive matches in every season except 2020-21 (0.485)"; C-07 (lines at 0.5 and p1 = 0.622 missing); C-08 (axis range and unit); C-04; C-05; C-09 |
| BQ-4 SPRT per season and fanless window | C-06 (`decision` as text), C-10 | C-01 e.g. "Without crowds the home share fits 0.5 better than p1 (closed doors p_hat 0.497)"; C-02 (H0 wording, L-10); C-04; C-05 (alpha 0.05, beta 0.10 per run, 30 runs, L-11); C-09 |
| DQ rule violations | C-06 (value labels), C-11 (severity named in the title) | run_id (C-11); a log axis or a table: 7,023 (DQ-103) next to 1 (DQ-107) hides the small bars |
| xG per season (DQ-301) | C-06 (values as text), C-11 | run_id (C-11) |
| Ingest checks | C-06, C-11 (`run_id` column) | none |
| Pipeline runs | C-06, C-11 (`run_id` column) | none |

Summary: all four Data Health panels follow the rules or need only a run_id line.
All seven product panels need an answer title (C-01), a source line (C-04), an uncertainty line (C-05) and a real-data mark (C-09).
Also needed: direct labels on the BQ-2 line chart and the BQ-3 bar chart (C-06); lines at 0.5 and p1 on the BQ-4 line chart (C-07).
No panel shows a referee or manager name (C-10).
