# Scope

What the project answers, what it hands in, and what it does not do. Questions: `docs/questions.md`.

## In scope

- Premier League, 26 seasons: 2000-01..2025-26, 380 matches each, 9,880 matches.
- Match-level data only: one row per match from DS-01 (Zenodo), manager changes from DS-02 (Wikipedia),
  crowd status from the date calendar (`docs/sources.md`).
- Four business questions, one method each: BQ-1 outliers, BQ-2 ANOM, BQ-3 CUSUM, BQ-4 SPRT.
- A retrospective audit: what deviated from the league's own baseline, and when.
- Two shocks as eras: VAR from 2019-20; closed doors 2020-06-17..2021-05-23 (capped windows separate).
- Phase 1 batch lakehouse on one machine (`docs/adr/0001-stack.md`), with a fallback that gives the same gold numbers.

## Deliverables

| Deliverable | Where | Done when |
|---|---|---|
| Code and docs | this folder: `pipelines/`, `orchestration/`, `dbt/`, `infra/`, `tests/`, `docs/`, `README.md` | `make test` and `make smoke` match the build page, section "Số phải ra" |
| Gold tables | `gold.*` in the lakehouse (21 tables), or `results/*.csv` on the fallback path | `make run` ends with `RUN_SUCCESS` |
| Dashboards | Superset "EPL product: four questions", "EPL data health"; export `bi/superset/epl_dashboards.zip` | `make import-bi` loads the export on a clean machine |
| Report | `report/`: problem, sources and licences, architecture, data model, data quality, locked plan, method verification, BQ-1..BQ-4, limitations, reproducibility | every number matches the frozen run |
| Slides | `slides/`: one question, one figure, one conclusion per BQ; architecture; data governance; limitations; demo | rehearsed within the time limit |
| Demo | `docs/demo.md` (script by minute) and a backup video | runs on a clean machine without network after the first download |

## Out of scope

- Player-level data: FPL, StatsBomb events, tracking data (open item O-01 below).
- Prediction of results or any trained model.
- Unstructured sources (commentary, SoccerNet, news text).
- Causal claims: "manager change caused", "referee is biased", "fans cause home advantage".
- Seasons before 2000-01, other leagues, cup matches.
- `Attendance` as crowd status (unreliable: DQ-104, DQ-106).
- xG analysis: the file's xG does not belong to its match from 2019-20 (DQ-301; open item O-02).
- End-of-season columns (`Season*`, `Qualification*`, trophies): they leak the future.
- Phase 2 streaming (Kafka, Spark): optional, only once Phase 1 is green.
- Production concerns: multi-user Superset, Iceberg table maintenance, backups.

## To confirm with the lecturer

Only the lecturer can answer these. Write the answer and the date it was given.

| Question | Answer | Date |
|---|---|---|
| Deadline for code, report and slides | TBD | TBD |
| Length of the presentation and demo | TBD | TBD |
| What is handed in: repo link, report format, slides, video, dashboard export | TBD | TBD |
| Live demo or recorded video | TBD | TBD |

## Open items for the team

| Id | Question | Status |
|---|---|---|
| O-01 | The team documents (README, `architecture.md`, `contracts/`) still describe an FPL player part (UC-01 player form, UC-02 player anomalies). Is it still in the scope to hand in? If yes: which BQs, and by when? It would come in as a new source plus new BQs (`README.md`, adding a BQ). | open |
| O-02 | xG in the Zenodo file does not belong to its match from 2019-20 (DQ-301, `docs/dq-rules.md`). BQ-1 variant B and the BQ-3 xG signal are dropped. Keep them dropped, or add a second xG source with a suitable licence? Report the defect to the dataset author? | open |
