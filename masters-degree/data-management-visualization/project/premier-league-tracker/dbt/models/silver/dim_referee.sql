SELECT
    referee_id,
    MIN(referee_name_canonical) AS referee_name_canonical
FROM {{ ref('bridge_referee_name') }}
GROUP BY referee_id
