MSc Data Science · HUST · Data Management & Visualization

# Part 1: Problem Statement & Research Story English Premier League Performance Analytics (2000 – 2026)

📂 Dataset: Zenodo [10.5281/zenodo.22055597](https://zenodo.org/records/22055597) 🗓 26 seasons · 9,880 matches · 65 columns 📌 Methods: Outlier Detection · ANOM · CUSUM · SPRT

§ 1

## Approach: Design Thinking

01Empathize

02Define

03Ideate

04Prototype

05Test

Part 1 covers stages 1–2. Remaining stages are addressed in Parts 2–6 of the full report.

Football analytics has matured from simple win-loss tallies into a discipline where clubs, broadcasters, and governing bodies make high-stakes decisions—squad investment, referee allocation, rule changes—on the basis of statistical evidence. Yet even large, well-curated datasets are rarely interrogated for *anomalies*: single matches that defy expectation, referees whose behavior diverges from their peers, the precise moment a team's fortunes structurally changed, or the quiet disappearance of home advantage during a season played behind closed doors.

This project applies four statistical process-control and sequential-testing methods to 26 seasons of English Premier League data. The goal is not prediction; it is **retrospective anomaly detection and structural-change attribution**—the kind of analysis that answers the questions clubs and journalists already have, but that typical dashboards do not answer.

§ 2

## Real-World Problem Context

Three actors in the football ecosystem share a common need: the ability to identify *when* something changed and *whether* that change is statistically meaningful, rather than noise.

### Club performance analysts

A club's data team asks: "Did our pressing game actually improve after the new manager arrived in January, or does it just look that way?" Eyeballing match-by-match results is unreliable. What is needed is a formal change-point detector—CUSUM—that flags the exact game-week at which a performance signal crossed a statistical threshold.

### Broadcast & journalism

Premier League broadcasters produce weekly "statistics of the round" segments. Finding genuinely anomalous matches—not just high-scoring ones, but statistically extreme across multiple dimensions simultaneously—requires a principled outlier-detection method, not just sorting by goals.

### Governing body & referees

The Professional Game Match Officials Board (PGMOB) oversees referee quality. A stakeholder question is: "Do any referees issue significantly more or fewer cards than the group mean, in a way that cannot be attributed to chance?" Analysis of Means (ANOM) is designed precisely for this group-comparison problem.

### The VAR & COVID natural experiments

Two exogenous shocks provide unique analytical opportunities:

2000/01 – 2017/18

Pre-xG era (baseline)

Goals, shots, cards, home/away results only. 18 full seasons of referee and home-advantage data.

2018/19

xG data becomes available in Zenodo dataset

Expected Goals added; shot quality analysis now possible. ANOM baseline expands.

2019/20 (Aug 2019)

VAR introduced — Natural Experiment 1

Video Assistant Referee changes penalty decisions, goals, and card rates. CUSUM can pinpoint impact; SPRT can test whether home-advantage odds changed.

2020/21 (Sep 2020 – May 2021)

COVID-19 season — Natural Experiment 2

Zero attendance. Home advantage, referee behavior, and yellow-card rates all changed in a single, clean intervention. SPRT provides a Bayesian-style test on whether home win probability reverted to 50 %.

2021/22 – 2025/26

Post-COVID recovery & VAR consolidation

Dataset covers to present day (26 seasons total). CUSUM can track whether home advantage has fully recovered.

**Governance note**

These two shocks also create schema drift: VAR-related columns (`var_incidents`, `var_outcome`) appear only from 2019/20; xG columns from 2018/19. The data pipeline must handle **nullable epochs**—a core data-governance challenge documented in Part 2.

§ 3

## Overarching Research Question

"What patterns of anomaly, structural change, and statistical bias have shaped English Premier League performance across 26 seasons (2000 – 2026), and how did two exogenous shocks—VAR (2019) and the COVID-19 fanless season (2020/21)—alter those patterns?"

This question is deliberately framed as a **retrospective audit**, not a forecasting problem. The four statistical methods are tools for a structured, evidence-based audit of the league's historical record. Each method answers one facet of the question.

**Scope boundary**

Analysis is limited to match-level aggregates available in the Zenodo dataset. Player-level event data (StatsBomb) and unstructured sources (SoccerNet commentary) are *not* in scope, ensuring the entire pipeline can be reproduced from a single, citable CSV source.

§ 4

## Business Questions

Four sub-questions operationalize the overarching question, each anchored to one statistical method and a specific cluster of columns in the dataset.

Outlier Detection

BQ-1: Which individual matches are statistically anomalous across multiple performance dimensions simultaneously?

Multi-variate z-score + IQR flagging on goals, shots-on-target, cards, fouls, and xG. Identify "freak" matches that defy all three axes at once—not just high-scoring or high-card outliers in isolation.

FTHG / FTAG HS / AS HY / AY / HR / AR HF / AF xGH / xGA

ANOM

BQ-2: Do individual referees issue yellow and red cards at rates that differ significantly from the league group mean?

Analysis of Means compares each referee's per-match card rate against the collective average with decision intervals. Identifies which officials are statistically strict or lenient—a governance-relevant finding for PGMOB.

Referee HY / AY HR / AR HF / AF

CUSUM

BQ-3: At what exact point in the season or multi-season arc did a team's performance structurally shift—and was that shift associated with a managerial change?

CUSUM applied to rolling goal-difference and shot-conversion per team. Change points are cross-referenced with the manager metadata columns to test whether the structural break coincides with a coaching change.

HomeTeam / AwayTeam FTHG / FTAG HS / AS / HST / AST HomeManager / AwayManager ManagerStartDate

SPRT

BQ-4: Is home advantage a statistically real effect—and did it collapse to chance level during the 2020/21 COVID fanless season?

Sequential Probability Ratio Test accumulates evidence across matches to test H₀ (home win probability = 0.5) against H₁ (p = historical mean ≈ 0.46). The test terminates when sufficient evidence accumulates, separately for the COVID season and surrounding seasons.

FTR (H/D/A) Attendance Season HomeAdvantageIndex IsDerby

**Column mapping note**

All column names above use the Zenodo dataset's naming convention (Reza Asadi, 2025). Columns marked with an asterisk (`HomeAdvantageIndex`, `IsDerby`) are pre-computed by the dataset author. The team will verify exact column names against the released CSV header before pipeline implementation.

§ 5

## Primary Data Source

The team has selected the Zenodo dataset as the single authoritative source for all four analyses. The rationale is documented here to satisfy the data-governance requirement.

| Attribute | Detail |
| --- | --- |
| DOI / Cite | 10.5281/zenodo.22055597 — Reza Asadi, Yasouj University (2025) |
| Coverage | 2000/01 – 2025/26 · 26 seasons · 9,880 matches |
| Columns | 65 columns: results, shots, fouls, cards, xG (2018+), VAR flags (2019+), manager metadata, derby flags, trophy records, referee names |
| Upstream sources | 11v11, FBref, Sky Sports, official PL website, StatMuse, Transfermarkt, ESPN (7 sources merged) |
| License | CC BY-NC 4.0 — citable, reproducible, non-commercial academic use |
| Included notebooks | 9 Jupyter Notebooks (EDA, cleaning, visualization) |
| Key advantage vs alternatives | Superset of football-data.co.uk (\~40 cols); adds xG, VAR, manager, derby — all needed for BQ-1 through BQ-4 |
| Schema drift | xG columns null before 2018/19; VAR columns null before 2019/20 — requires explicit handling in Bronze → Silver pipeline |

**Why not football-data.co.uk?**

The football-data.co.uk source (Đạt's proposal) is excellent for CUSUM/SPRT and was used in the peer-reviewed Beggs & Bond (2020) paper. However, it lacks xG (needed for BQ-1 multi-variate outlier detection) and manager metadata (needed for BQ-3 change-point attribution). The Zenodo dataset is a strict superset and is the team's unanimous choice. The Beggs & Bond paper remains a key methodological reference.

§ 6

## Narrative Thread (Storytelling Consistency)

Across all deliverables—data layer, pipeline, warehouse, dashboard, findings—the project follows a single storyline:

The Storyline

**Act 1 — The League as a System.** The EPL across 26 seasons is first characterized as a stable statistical process: average goals, home-win rates, referee card rates, and shot conversion all oscillate within predictable bands. We establish the *baseline*.

**Act 2 — Anomalies at the Match Level.** Against that baseline, we surface the matches that broke the system (BQ-1) and the referees who consistently operated outside the group mean (BQ-2).

**Act 3 — Structural Breaks Over Time.** CUSUM reveals the game-weeks where individual clubs' fortunes shifted (BQ-3). Manager arrival dates are overlaid to ask whether coaching changes caused—or merely coincided with—the break.

**Act 4 — Two Experiments the League Ran on Itself.** VAR and the fanless COVID season were unplanned natural experiments. SPRT provides a sequential, probabilistic answer to whether home advantage is real and whether it disappeared (BQ-4). The dashboard closes by tracking home-advantage recovery through 2025/26.

Every chart, table, and pipeline decision in subsequent parts is anchored to one of these four acts. A visualization exists only if it advances the story; a pipeline step exists only if it produces a column one of the four BQs consumes.

§ 7

## How This Part Anchors the Remaining Sections

Part 2

Data Layer & Governance

Documents Zenodo as data source vs dataset. Addresses nullable epochs (xG, VAR), referee name normalization (5 spelling variants), and schema drift between seasons. Lineage diagram: 7 upstream sources → Zenodo CSV → Bronze ingestion.

Part 3

Architecture

Medallion architecture (Bronze / Silver / Gold) over DuckDB. Justifies why DuckDB is chosen: lightweight, analytical, runs locally, no server required for academic demo. Diagrams data flow for each BQ.

Part 4

Pipeline

ETL steps: ingest raw CSV → Bronze; clean, normalize referees, impute nulls for pre-xG era → Silver; compute pre-aggregates (rolling form, CUSUM scores, home-advantage index, referee strictness index) → Gold.

Part 5

Data Warehouse

Star schema: `fact_match` (one row per match) + dimension tables `dim_team`, `dim_referee`, `dim_season`, `dim_manager`. Pre-computed metrics stored in Gold layer avoid redundant calculation in dashboard queries.

Part 6

Findings & Dashboard

Four dashboard panels, one per BQ. Each panel answers exactly one business question using exactly one statistical method. Visualization choice is justified by the insight it surfaces (chart type ≠ decoration).

Group Project · MSc Data Science · HUST Methods: Outlier Detection · ANOM · CUSUM · SPRT Dataset: [Zenodo 22055597](https://zenodo.org/records/22055597) · CC BY-NC 4.0 Reference: Beggs & Bond (2020), *Sport, Business and Management*