CREATE OR REPLACE TABLE staging.applications AS
SELECT
    ra.application_id,
    ra.candidate_id,
    ra.vacancy_id,
    ra.applied_at,
    ra.stage,
    ra.source
FROM raw.applications AS ra
JOIN staging.candidates AS c
    ON c.candidate_id = ra.candidate_id
JOIN staging.vacancies AS v
    ON v.vacancy_id = ra.vacancy_id
WHERE NOT EXISTS (
    SELECT 1
    FROM UNNEST(ra.stage_history) AS h(history)
    WHERE history.changed_at < ra.applied_at
);