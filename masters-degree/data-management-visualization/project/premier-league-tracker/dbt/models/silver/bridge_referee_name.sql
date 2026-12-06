WITH distinct_refs AS (
    SELECT DISTINCT raw_referee_name
    FROM {{ ref('stg_zenodo_epl_matches') }}
    WHERE raw_referee_name IS NOT NULL
),
normalized AS (
    SELECT
        raw_referee_name,
        TRIM(
            REGEXP_REPLACE(
                REGEXP_REPLACE(raw_referee_name, '\.', '', 'g'),
                '\s+', ' ', 'g'
            )
        ) AS referee_name_canonical
    FROM distinct_refs
)
SELECT
    raw_referee_name,
    {{ slugify('referee_name_canonical') }} AS referee_id,
    referee_name_canonical
FROM normalized
