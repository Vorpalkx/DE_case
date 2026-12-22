CREATE OR REPLACE TABLE staging.vacancies AS
WITH batch1_normalized AS (
    SELECT
        vacancy_id,
        employer_id,
        title,
        category,
        regexp_replace(salary_range, '^-', '') AS normalized_salary_range,
        status,
        published_at,
        closed_at
    FROM raw.vacancies_batch1
),
batch1 AS (
    SELECT
        vacancy_id,
        employer_id,
        title,
        category,
        TRY_CAST(split_part(normalized_salary_range, '-', 1) AS BIGINT) AS salary_min,
        TRY_CAST(split_part(normalized_salary_range, '-', 2) AS BIGINT) AS salary_max,
        status,
        published_at,
        closed_at
    FROM batch1_normalized
    WHERE status IN ('closed', 'archived', 'open')
      AND NOT EXISTS (
          SELECT 1
          FROM raw.vacancies_batch2 AS b2
          WHERE b2.vacancy_id = batch1_normalized.vacancy_id
      )
),
batch2 AS (
    SELECT
        vacancy_id,
        employer_id,
        title,
        category,
        CAST(ABS(salary.min) AS BIGINT) AS salary_min,
        CAST(salary.max AS BIGINT) AS salary_max,
        status,
        published_at,
        closed_at
    FROM raw.vacancies_batch2
    WHERE status IN ('closed', 'archived', 'open')
)
SELECT * FROM batch1
UNION ALL
SELECT * FROM batch2;