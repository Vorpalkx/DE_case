CREATE OR REPLACE TABLE staging.application_stage_history AS
SELECT
    ra.application_id,
    h.history.stage AS stage,
    h.history.changed_at AS changed_at
FROM raw.applications AS ra
JOIN staging.applications AS sa
    ON sa.application_id = ra.application_id
CROSS JOIN UNNEST(ra.stage_history) AS h(history);