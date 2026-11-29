# Data-quality rules

`error` blocks the run before gold (WAP gate). `warn` counts and lists rows; the analysis handles them.
Code: `pipelines/transform/quality.py` (row rules), `quality.manager_rule`, `quality.referee_rule`.
Counts on the real file: see `results/dq_report.csv` after a run.

| Id | Severity | Rule | Handling in the analysis |
|---|---|---|---|
| DQ-001 | error | match_id unique, (season, home, away) unique | |
| DQ-002 | error | 380 matches per season | |
| DQ-003 | error | 19 home + 19 away matches per team-season | |
| DQ-004 | error | date, kickoff, teams, goals, result, referee not null | |
| DQ-005 | error | result agrees with the score | |
| DQ-006 | error | all counts >= 0 | |
| DQ-007 | error | match date between 1 July and 31 August of the next year | |
| DQ-008 | error | shots, shots on target, fouls, corners, cards not null | |
| DQ-009 | error | half-time goals <= full-time goals | |
| DQ-010 | error | xG for both teams from 2019-20 | BQ-1 variant B and BQ-3 xGD depend on it |
| DQ-101 | warn | shots on target > shots | kept; shots are not a BQ-1 dimension |
| DQ-102 | warn | goals > shots on target | kept; own goals explain part |
| DQ-103 | warn | xG null before 2019-20 | expected epoch; variant A has no xG |
| DQ-104 | warn | attendance > 0 for a closed-doors match | crowd status taken from the date calendar |
| DQ-105 | warn | attendance = 0 outside the restriction window | |
| DQ-106 | warn | same non-zero attendance as the previous row of the file, other ground | Attendance is not used by any BQ |
| DQ-107 | warn | 3 or more red cards for one team | check against a match report |
| DQ-108 | warn | kickoff time not HH:MM (repaired in silver) | |
| DQ-201 | warn | team-season "changed manager in season": Zenodo disagrees with Wikipedia | BQ-3 uses Wikipedia dates |
| DQ-202 | warn | referee names that differ only slightly (difflib >= 0.85) | merge before ANOM if any appear |
