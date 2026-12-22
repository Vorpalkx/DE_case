CREATE OR REPLACE TABLE marts.time_to_close_by_category AS
WITH vacancy_closing_times AS (
    SELECT
        vacancy_id,
        category,
        DATE_DIFF('day', published_at, closed_at) AS days_to_close
    FROM staging.vacancies
    WHERE status IN ('closed', 'archived')
        AND published_at IS NOT NULL
        AND closed_at IS NOT NULL
        AND closed_at >= published_at
),
application_hiring_times AS (
    SELECT
        a.application_id,
        v.category,
        DATE_DIFF(
            'day',
            MIN(h.changed_at) FILTER (WHERE h.stage = 'response'),
            MIN(h.changed_at) FILTER (WHERE h.stage = 'hired')
        ) AS days_to_hire
    FROM staging.applications AS a
    JOIN staging.vacancies AS v
        ON a.vacancy_id = v.vacancy_id
    JOIN staging.application_stage_history AS h
        ON a.application_id = h.application_id
    GROUP BY a.application_id, v.category
    HAVING
        COUNT(*) FILTER (WHERE h.stage = 'response') > 0
        AND COUNT(*) FILTER (WHERE h.stage = 'hired') > 0
),
hiring_times_by_category AS (
    SELECT
        category,
        MEDIAN(days_to_hire)::NUMERIC(10, 2) AS median_days_to_hire
    FROM application_hiring_times
    GROUP BY category
)
SELECT
    v.category,
    AVG(v.days_to_close)::NUMERIC(10, 2) AS avg_days_to_close,
    MEDIAN(v.days_to_close)::NUMERIC(10, 2) AS median_days_to_close,
    COUNT(*) AS vacancies_count,
    h.median_days_to_hire
FROM vacancy_closing_times AS v
LEFT JOIN hiring_times_by_category AS h
    ON v.category = h.category
GROUP BY v.category, h.median_days_to_hire;
CREATE OR REPLACE TABLE marts.hiring_funnel_by_category AS
WITH application_stages AS (
    SELECT
        a.application_id,
        v.category,
        MAX(CASE WHEN h.stage = 'response' THEN 1 ELSE 0 END) AS response,
        MAX(CASE WHEN h.stage = 'viewed' THEN 1 ELSE 0 END) AS viewed,
        MAX(CASE WHEN h.stage = 'interview' THEN 1 ELSE 0 END) AS interview,
        MAX(CASE WHEN h.stage = 'offer' THEN 1 ELSE 0 END) AS offer,
        MAX(CASE WHEN h.stage = 'hired' THEN 1 ELSE 0 END) AS hired,
        MAX(CASE WHEN h.stage = 'rejected' THEN 1 ELSE 0 END) AS rejected
    FROM staging.applications AS a
    JOIN staging.vacancies AS v
        ON v.vacancy_id = a.vacancy_id
    JOIN staging.application_stage_history AS h
        ON h.application_id = a.application_id
    GROUP BY
        a.application_id,
        v.category
),
funnel_counts AS (
    SELECT
        category,
        SUM(response) AS response_count,
        SUM(viewed) AS viewed_count,
        SUM(interview) AS interview_count,
        SUM(offer) AS offer_count,
        SUM(hired) AS hired_count,
        SUM(CASE
            WHEN rejected = 1 AND viewed = 0 THEN 1 ELSE 0
        END) AS rejected_after_response,
        SUM(CASE
            WHEN rejected = 1 AND viewed = 1 AND interview = 0
            THEN 1 ELSE 0
        END) AS rejected_after_viewed,
        SUM(CASE
            WHEN rejected = 1 AND interview = 1 AND offer = 0
            THEN 1 ELSE 0
        END) AS rejected_after_interview,
        SUM(CASE
            WHEN rejected = 1 AND offer = 1 AND hired = 0
            THEN 1 ELSE 0
        END) AS rejected_after_offer
    FROM application_stages
    GROUP BY category
)
SELECT
    category,
    response_count,
    viewed_count,
    interview_count,
    offer_count,
    hired_count,
    ROUND(
        100.0 * viewed_count /
        NULLIF(viewed_count + rejected_after_response, 0), 2
    ) AS response_to_viewed_pct,
    ROUND(
        100.0 * interview_count /
        NULLIF(interview_count + rejected_after_viewed, 0), 2
    ) AS viewed_to_interview_pct,
    ROUND(
        100.0 * offer_count /
        NULLIF(offer_count + rejected_after_interview, 0), 2
    ) AS interview_to_offer_pct,
    ROUND(
        100.0 * hired_count /
        NULLIF(hired_count + rejected_after_offer, 0), 2
    ) AS offer_to_hired_pct
FROM funnel_counts
ORDER BY category;
CREATE OR REPLACE TABLE marts.applications_per_vacancy AS
SELECT
    v.vacancy_id,
    v.title,
    v.category,
    COUNT(DISTINCT a.application_id) AS applications_count,
    COUNT(DISTINCT ra.application_id) AS raw_applications_count
FROM staging.vacancies AS v
LEFT JOIN staging.applications AS a
    ON v.vacancy_id = a.vacancy_id
LEFT JOIN raw.applications AS ra
    ON v.vacancy_id = ra.vacancy_id
GROUP BY v.vacancy_id, v.title, v.category;