-- DS-08 rows typed and slugged. Bronze is append-only: per season keep the revision ingested last (by _ingested_at, not the
-- highest revision id, so a pin rolled back and re-ingested wins), one row per (_revision_id, _source_row_num).
-- Rows with NULL team (club not in team_map) are skipped (DS-08 parse_rules.nulls).
WITH latest AS (
    SELECT *
    FROM {{ source('bronze', 'wiki_manager_changes') }}
    QUALIFY _revision_id = FIRST_VALUE(_revision_id) OVER (PARTITION BY season_id ORDER BY _ingested_at DESC)
        AND ROW_NUMBER() OVER (PARTITION BY _revision_id, _source_row_num ORDER BY _ingested_at DESC) = 1
)
SELECT
    season_id,
    {{ slugify('team') }} AS team_id,
    CAST(vacancy_date AS DATE) AS vacancy_date,
    CAST(appointment_date AS DATE) AS appointment_date,
    {{ manager_slug('outgoing') }} AS outgoing_manager_id,
    {{ manager_name('outgoing') }} AS outgoing_manager_name,
    {{ manager_slug('incoming') }} AS incoming_manager_id,
    {{ manager_name('incoming') }} AS incoming_manager_name,
    incoming_interim,
    outgoing_interim,
    _revision_id,
    _source_row_num,
    _source_id,
    _ingested_at,
    _run_id,
    _schema_version
FROM latest
WHERE team IS NOT NULL
