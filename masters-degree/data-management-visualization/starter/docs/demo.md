# Demo script

Live demo on the laptop, with a recorded video as fallback. Default length 12 minutes; the lecturer's
length is in `docs/scope.md` (TBD until confirmed): cut steps marked "optional" first.

## Before the session (not on the clock)

- The day before: `make clean && make up && make smoke && make run ZENODO=<csv>`; check the numbers against the page's table "Số phải ra".
- Network is not needed after that: the Zenodo CSV sits in `data/landing/`, the Wikipedia pages in `data/cache/`, the DuckDB extensions in the images.
- One hour before: `make up` (about 1 minute), `make smoke`; open three tabs: Dagster http://127.0.0.1:3000,
  Superset http://127.0.0.1:8088 (logged in as admin), a terminal in `starter/`.
- Keep the fallback video and `results/fig/` (from `make run-lite` or `run_local`) on the desktop.

## Script

| Min | Step | Screen | What to say |
|---|---|---|---|
| 0–1 | Question | slide 1 | 26 seasons, 9,880 matches; an audit of what happened, four questions, four methods. |
| 1–2 | Data | slide 2 | Two sources, pinned by SHA-256 and revision id; three defects found (xG, Attendance, column names). |
| 2–4 | Stack | terminal: `make smoke` | Five services healthy; each principal can do its job and nothing else: `svc_bi` reading bronze gets 403. |
| 4–6 | Pipeline | Dagster: launch `epl_batch` (or show the last run) | 13 assets in order; dbt `PASS=47 WARN=8 ERROR=0`; DQ gate: 0 blocking violations, xG quarantined. |
| 6–7 | WAP gate (optional) | terminal: the planted fault of step `mo-hinh-du-lieu` | Drop one staged table: `gold_audit` fails, `promote_gold` does not run, the gold snapshot id is unchanged. |
| 7–11 | Answers | Superset: "EPL product: four questions" | One row per BQ; read each title as the answer, then the uncertainty line (slides 6–9 have the same figures). |
| 11–12 | Data health | Superset: "EPL data health" | DQ violations, xG check per season, ingest counts, pipeline runs. |
| — | Streaming (optional) | `make up-stream`, `make replay SEASON=2020-21`, Spark UI http://127.0.0.1:4040, `make smoke-stream` | Only if Phase 2 is part of the submission and time allows. A replay of one season stands in for a live feed; the running table ends on the real final standings (Man City 86); sending the season twice does not count a match twice. |

After the WAP step, `make run` rebuilds the dropped table; do it after the demo, not during it.

## If something fails

| Symptom | Do |
|---|---|
| a service is not healthy after `make up` | `make logs`; if not fixed in 2 minutes, switch to the video |
| Dagster run fails live | show the last green run in Dagster → Runs; the gold tables still hold its snapshot |
| Superset does not load | `make up-lite && make run-lite` takes about 2 minutes, or show `results/fig/` |

## Rehearsal

- Rehearse once on a clean clone: clone, `make up`, `make smoke`, `make run`, both dashboards, in one sitting.
- Time each step; trim the optional steps to fit the lecturer's length.
- Record the fallback video at the final rehearsal, with the same data freeze (`docs/data-freeze.md`).
