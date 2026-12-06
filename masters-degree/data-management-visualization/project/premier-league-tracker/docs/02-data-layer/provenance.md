# 🔍 DL-04 · Provenance & Lineage

## 🏷️ Mandatory provenance columns (bronze → gold)
| Column | Type | Meaning |
|---|---|---|
| `_source_id` | string | Source ID in DL-01 (e.g. `DS-01`, `DS-08`) |
| `_ingested_at` | timestamp UTC | Ingest time |
| `_run_id` | string | ID of the job run that produced the record (Dagster `run_id`) |
| `_schema_version` | string | Version of the DL-02 contract used for validation |
| `_source_row_num` | integer | 1-based row of the record in its source unit: CSV data line for `DS-01` (file line − 1 header line); row of the parsed "Managerial changes" table of one page, in page order, for `DS-08` |
| `_event_ts` | timestamp UTC | Event time / `kickoff_time` (batch and Phase 2 stream) |

### `DS-08` extra provenance (Wikipedia, CC BY-SA 4.0)
| Column | Type | Meaning |
|---|---|---|
| `_revision_id` | string (digits) | Wikipedia revision parsed (`"wgRevisionId"` in the page); one per season page; must equal the pinned id in `contracts/sources.yaml` (`DS-08.pinning`) |
| `_page_title` | string | Article title, `YYYY–YY FA Premier League` up to `2006-07`, `YYYY–YY Premier League` from `2007-08` |
| `_fetched_at` | timestamp UTC | HTTP fetch time of the cached page (fetch manifest, action `fetched`); a run that parses the cache keeps the original fetch time |

- Exact text of any `DS-08` row: `https://en.wikipedia.org/w/index.php?oldid=<_revision_id>`, section "Managerial changes", row `_source_row_num`.
- A changed `_revision_id` is a new source version: compare revision ids before comparing counts across runs.
- Contract: `contracts/schemas/wiki_manager_changes.schema.json` requires all `DS-08` provenance columns; `278` of `278` parsed rows of the reference run pass once these columns are attached.

## 🌿 Lineage
- Lineage unit = Iceberg table in AP-03 (`contracts/datasets.yaml`) + `dbt docs` + Iceberg `$snapshots`.
- Each run, the Dagster job writes 1 **run record** to `ops.pipeline_runs`: `run_id, job, inputs[], outputs[], started_at, ended_at, status, records_in, records_out` (envelope in DL-06).
- Graph (tables in `docs/02-data-layer/data-model.md`):

```mermaid
flowchart LR
  DS01["DS-01 Zenodo CSV<br/>DOI 10.5281/zenodo.22055597"] --> BZ["bronze.zenodo_epl_matches_raw<br/>_run_id, _source_row_num"]
  BZ -. contract failures .-> Q["quarantine/"]
  DS08["DS-08 Wikipedia season pages<br/>26 pinned revision ids"] --> BW["bronze.wiki_manager_changes<br/>_revision_id, _page_title, _fetched_at"]
  BW -. contract failures .-> Q
  BZ --> STG["staging.stg_zenodo_epl_matches"]
  STG --> FM["silver.fact_match"] --> FTM["silver.fact_team_match"]
  STG --> DIMS["silver.dim_season, dim_team,<br/>dim_referee, bridge_referee_name"]
  STG --> FTS["silver.fact_team_season_summary"]
  FTM --> FTS
  STG --> INT["silver.int_team_match_base<br/>(staging unpivoted)"]
  BW --> DMT["silver.dim_manager,<br/>silver.dim_manager_tenure"]
  INT --> DMT
  DMT --> FM
  FM --> G1["gold.bq1_match_outliers"]
  FM --> G2["gold.bq2_referee_anom"]
  FTM --> G3["gold.bq3_team_cusum"]
  DMT --> G3
  FM --> G4["gold.bq4_home_advantage_sprt"]
  FM --> GM["gold.dataset_meta"]
```

- Build order has no cycle: the tenure assignment reads `silver.int_team_match_base` (staging unpivoted), never `fact_match` or `fact_team_match` (`data-model.md`, Manager tenure from DS-08).
- `DS-08` enters only `silver.dim_manager` and `silver.dim_manager_tenure`, and through `tenure_id` reaches `silver.fact_match`, `silver.fact_team_match` and `gold.bq3_team_cusum`. Zenodo manager columns reach no Gold table (`DQI-007`).

## 🔁 Trace-back checks
A Gold row must lead back to one source row without guessing. Run after every promote; a miss fails the run.

| Check | Path | Pass condition |
|---|---|---|
| TB-1 Gold → CSV row | `gold.bq1..bq4` row → `match_id` → `silver.fact_match` (`_run_id`, `_source_row_num`) → `bronze.zenodo_epl_matches_raw` same keys → line `_source_row_num + 1` of the landed CSV of that run | every Gold `match_id` resolves to exactly `1` bronze row (`9,880` of `9,880`), and `HomeGoal`/`AwayGoal` of that row equal the Silver goals |
| TB-2 Gold → wiki revision | `gold.bq3_team_cusum.tenure_id` → `silver.dim_manager_tenure` (`start_ds08_revision_id`, `start_ds08_season_id`, `start_ds08_row_num`) → `bronze.wiki_manager_changes` same keys | every tenure with `start_source` in (`ds08_appointment`, `unlisted_caretaker`) (`320` of `406`) resolves to exactly `1` bronze row whose `appointment_date` (or `vacancy_date` for a gap) equals `tenure_start_date`; the other `86` have `start_source = 'spell_start'` and NULL keys |
| TB-3 Pinned revisions | `bronze.wiki_manager_changes._revision_id` per `season_id` vs `DS-08.pinning.pinned_revisions` | `26` of `26` seasons equal (reference run: fetch manifest and parsed pages agree for `26` of `26`) |

```sql
-- TB-1 (needs _source_row_num on silver.fact_match: REQ-14 in data-model.md)
SELECT count(*) AS gold_rows, count(b._source_row_num) AS resolved,
       count(*) FILTER (WHERE CAST(b.HomeGoal AS INT) <> f.home_goals OR CAST(b.AwayGoal AS INT) <> f.away_goals) AS value_mismatch
FROM gold.bq1_match_outliers g
JOIN silver.fact_match f USING (match_id)
LEFT JOIN bronze.zenodo_epl_matches_raw b ON b._run_id = f._run_id AND b._source_row_num = f._source_row_num;
-- expect 9880, 9880, 0

-- TB-2 (needs start_ds08_* on silver.dim_manager_tenure: REQ-14)
SELECT count(*) FILTER (WHERE t.start_source <> 'spell_start') AS traced,
       count(w._source_row_num) AS resolved,
       count(*) FILTER (WHERE t.tenure_start_date <> CASE t.start_source WHEN 'unlisted_caretaker'
                         THEN w.vacancy_date::DATE ELSE w.appointment_date::DATE END) AS date_mismatch
FROM silver.dim_manager_tenure t
LEFT JOIN bronze.wiki_manager_changes w
  ON w._revision_id = t.start_ds08_revision_id AND w.season_id = t.start_ds08_season_id
 AND w._source_row_num = t.start_ds08_row_num;
-- expect 320, 320, 0
```
