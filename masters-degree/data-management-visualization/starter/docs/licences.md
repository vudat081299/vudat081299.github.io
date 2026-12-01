# Licences

Sources and versions: `docs/sources.md`. This is a reading of the licence terms for a student project, not legal advice.

## DS-01 · Zenodo match CSV · CC BY-NC 4.0

- Licence text: https://creativecommons.org/licenses/by-nc/4.0/
- Allowed: copy, share, adapt (clean, aggregate, derive tables and figures).
- Conditions: credit the author and the record; link the licence; say what was changed.
- Not allowed: commercial use of the data or of anything derived from it.
- Derived gold tables, figures and dashboards inherit the non-commercial condition.

## DS-02 · Wikipedia season articles · CC BY-SA 4.0

- Licence text: https://creativecommons.org/licenses/by-sa/4.0/
- The project takes facts only (team, dates, manner of departure, manager names for matching); it does not
  republish article text.
- Text copied or adapted from an article must be credited (article title + revision id) and shared under
  CC BY-SA 4.0.
- Manager names never appear in a dashboard, figure or report table (`tests/infra/test_registry.py` checks the panels).

## REF-01 · Crowd calendar

- Own work: five dates in `pipelines/common/calendar.py`. Each date cites its public source in `docs/data-card.md`.

## What goes into git

| Item | Commit? | Why |
|---|---|---|
| Code, dbt models, tests, docs, contracts, infra | yes | own work |
| `samples/` | yes | invented rows only (`samples/make_samples.py`), never real rows |
| `dbt/seeds/team_name_map.csv` | yes | club spellings, own mapping, no data rows |
| Pinned SHA-256, download URL, revision ids | yes | provenance, no data |
| `data/` (landing CSV, bronze, silver, gold, `cache/` HTML), `*.parquet`, `*.duckdb` | no | DS-01 is non-commercial and the repo may be public; DS-02 HTML is a full copy of the articles |
| `results/` | no | outputs of a run, rebuilt by `python -m pipelines.run_local` or `make run` |
| `infra/.env` | no | local passwords |

- `.gitignore` of this folder blocks all of the "no" rows.
- Check before a push: `git ls-files | grep -iE '\.(parquet|duckdb)$|data/|results/'` prints nothing.

## How to cite

DS-01, in the report and on every dashboard footer:

> Reza Asadi (2026). *Comprehensive English Premier League Match Dataset (2000-2026)*, version 1.1.0. Zenodo.
> DOI 10.5281/zenodo.22055597. CC BY-NC 4.0.

DS-02, once in the report, with the table of revisions from `docs/sources.md`:

> Wikipedia contributors. "YYYY–YY Premier League" (or "YYYY–YY FA Premier League" up to 2006-07), section
> "Managerial changes", revision <revision id>. Wikipedia, The Free Encyclopedia. CC BY-SA 4.0.

- Revision ids: `data/bronze/manifest_wiki.csv` and column `revision_id` of `bronze.wiki_manager_coverage`.
- Changes made to DS-01 (state them under the citation): types cast, kickoff time repaired in one row, end-of-season
  and trophy columns dropped, xG quarantined for 2019-20..2025-26 (DQ-301).
