
from pathlib import Path

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "hireflow.duckdb"


def main():
    con = duckdb.connect(str(DB_PATH), read_only=True)

    checks = [
       # Primary keys: duplicates
        (
            "Duplicate employers",
            """
            SELECT COUNT(*) - COUNT(DISTINCT employer_id)
            FROM staging.employers
            """
        ),
        (
            "Duplicate candidates",
            """
            SELECT COUNT(*) - COUNT(DISTINCT candidate_id)
            FROM staging.candidates
            """
        ),
        (
            "Duplicate vacancies",
            """
            SELECT COUNT(*) - COUNT(DISTINCT vacancy_id)
            FROM staging.vacancies
            """
        ),
        (
            "Duplicate applications",
            """
            SELECT COUNT(*) - COUNT(DISTINCT application_id)
            FROM staging.applications
            """
        ),

        # Primary keys: NULL values
        (
            "NULL employer IDs",
            """
            SELECT COUNT(*)
            FROM staging.employers
            WHERE employer_id IS NULL
            """
        ),
        (
            "NULL candidate IDs",
            """
            SELECT COUNT(*)
            FROM staging.candidates
            WHERE candidate_id IS NULL
            """
        ),
        (
            "NULL vacancy IDs",
            """
            SELECT COUNT(*)
            FROM staging.vacancies
            WHERE vacancy_id IS NULL
            """
        ),
        (
            "NULL application IDs",
            """
            SELECT COUNT(*)
            FROM staging.applications
            WHERE application_id IS NULL
            """
        ),

        # Foreign keys
        (
            "Applications with missing candidates",
            """
            SELECT COUNT(*)
            FROM staging.applications AS a
            LEFT JOIN staging.candidates AS c
                ON c.candidate_id = a.candidate_id
            WHERE c.candidate_id IS NULL
            """
        ),
        (
            "Applications with missing vacancies",
            """
            SELECT COUNT(*)
            FROM staging.applications AS a
            LEFT JOIN staging.vacancies AS v
                ON v.vacancy_id = a.vacancy_id
            WHERE v.vacancy_id IS NULL
            """
        ),
        (
            "Vacancies with missing employers",
            """
            SELECT COUNT(*)
            FROM staging.vacancies AS v
            LEFT JOIN staging.employers AS e
                ON e.employer_id = v.employer_id
            WHERE e.employer_id IS NULL
            """
        ),
        (
            "History events without applications",
            """
            SELECT COUNT(*)
            FROM staging.application_stage_history AS h
            LEFT JOIN staging.applications AS a
                ON a.application_id = h.application_id
            WHERE a.application_id IS NULL
            """
        ),

        # Application history
        (
            "Applications without history",
            """
            SELECT COUNT(*)
            FROM staging.applications AS a
            LEFT JOIN staging.application_stage_history AS h
                ON h.application_id = a.application_id
            WHERE h.application_id IS NULL
            """
        ),

        # Marts: row counts
        (
            "Incorrect time_to_close row count",
            """
            SELECT ABS(
                (SELECT COUNT(*) FROM marts.time_to_close_by_category)
                -
                (
                    SELECT COUNT(DISTINCT category)
                    FROM staging.vacancies
                    WHERE status IN ('closed', 'archived')
                      AND published_at IS NOT NULL
                      AND closed_at IS NOT NULL
                      AND closed_at >= published_at
                )
            )
            """
        ),
        (
            "Incorrect hiring_funnel row count",
            """
            SELECT ABS(
                (SELECT COUNT(*) FROM marts.hiring_funnel_by_category)
                -
                (
                    SELECT COUNT(DISTINCT v.category)
                    FROM staging.applications AS a
                    JOIN staging.vacancies AS v
                        ON v.vacancy_id = a.vacancy_id
                    JOIN staging.application_stage_history AS h
                        ON h.application_id = a.application_id
                )
            )
            """
        ),
        (
            "Incorrect applications_per_vacancy row count",
            """
            SELECT ABS(
                (SELECT COUNT(*) FROM marts.applications_per_vacancy)
                -
                (SELECT COUNT(*) FROM staging.vacancies)
            )
            """
        ),

        # Marts: applications_per_vacancy integrity
        (
            "Vacancies missing from applications_per_vacancy",
            """
            SELECT COUNT(*)
            FROM staging.vacancies AS v
            LEFT JOIN marts.applications_per_vacancy AS m
                ON m.vacancy_id = v.vacancy_id
            WHERE m.vacancy_id IS NULL
            """
        ),
        (
            "Extra vacancies in applications_per_vacancy",
            """
            SELECT COUNT(*)
            FROM marts.applications_per_vacancy AS m
            LEFT JOIN staging.vacancies AS v
                ON v.vacancy_id = m.vacancy_id
            WHERE v.vacancy_id IS NULL
            """
        ),

        # Marts: time_to_close_by_category integrity
        (
            "Categories missing from time_to_close",
            """
            SELECT COUNT(*)
            FROM (
                SELECT DISTINCT category
                FROM staging.vacancies
                WHERE status IN ('closed', 'archived')
                  AND published_at IS NOT NULL
                  AND closed_at IS NOT NULL
                  AND closed_at >= published_at
            ) AS source
            LEFT JOIN marts.time_to_close_by_category AS mart
                ON source.category IS NOT DISTINCT FROM mart.category
            WHERE mart.category IS NULL
              AND source.category IS NOT NULL
            """
        ),
        (
            "Extra categories in time_to_close",
            """
            SELECT COUNT(*)
            FROM marts.time_to_close_by_category AS mart
            LEFT JOIN (
                SELECT DISTINCT category
                FROM staging.vacancies
                WHERE status IN ('closed', 'archived')
                  AND published_at IS NOT NULL
                  AND closed_at IS NOT NULL
                  AND closed_at >= published_at
            ) AS source
                ON mart.category IS NOT DISTINCT FROM source.category
            WHERE source.category IS NULL
              AND mart.category IS NOT NULL
            """
        ),

        # Marts: hiring_funnel_by_category integrity
        (
            "Categories missing from hiring_funnel",
            """
            SELECT COUNT(*)
            FROM (
                SELECT DISTINCT v.category
                FROM staging.applications AS a
                JOIN staging.vacancies AS v
                    ON v.vacancy_id = a.vacancy_id
                JOIN staging.application_stage_history AS h
                    ON h.application_id = a.application_id
            ) AS source
            LEFT JOIN marts.hiring_funnel_by_category AS mart
                ON source.category IS NOT DISTINCT FROM mart.category
            WHERE mart.category IS NULL
              AND source.category IS NOT NULL
            """
        ),
        (
            "Extra categories in hiring_funnel",
            """
            SELECT COUNT(*)
            FROM marts.hiring_funnel_by_category AS mart
            LEFT JOIN (
                SELECT DISTINCT v.category
                FROM staging.applications AS a
                JOIN staging.vacancies AS v
                    ON v.vacancy_id = a.vacancy_id
                JOIN staging.application_stage_history AS h
                    ON h.application_id = a.application_id
            ) AS source
                ON mart.category IS NOT DISTINCT FROM source.category
            WHERE source.category IS NULL
              AND mart.category IS NOT NULL
            """
        ),

        # Marts: hiring_funnel_by_category counts
        (
            "NULL funnel counts",
            """
            SELECT COUNT(*)
            FROM marts.hiring_funnel_by_category
            WHERE response_count IS NULL
               OR viewed_count IS NULL
               OR interview_count IS NULL
               OR offer_count IS NULL
               OR hired_count IS NULL
            """
        ),
        (
            "Negative funnel counts",
            """
            SELECT COUNT(*)
            FROM marts.hiring_funnel_by_category
            WHERE response_count < 0
               OR viewed_count < 0
               OR interview_count < 0
               OR offer_count < 0
               OR hired_count < 0
            """
        ),

        # Marts: hiring_funnel_by_category percentages
        (
            "Invalid funnel percentages",
            """
            SELECT COUNT(*)
            FROM marts.hiring_funnel_by_category
            WHERE response_to_viewed_pct < 0
               OR response_to_viewed_pct > 100
               OR viewed_to_interview_pct < 0
               OR viewed_to_interview_pct > 100
               OR interview_to_offer_pct < 0
               OR interview_to_offer_pct > 100
               OR offer_to_hired_pct < 0
               OR offer_to_hired_pct > 100
            """
        ),

        # Marts: time_to_close_by_category metrics
        (
            "NULL vacancies_count",
            """
            SELECT COUNT(*)
            FROM marts.time_to_close_by_category
            WHERE vacancies_count IS NULL
            """
        ),
        (
            "Negative vacancies_count",
            """
            SELECT COUNT(*)
            FROM marts.time_to_close_by_category
            WHERE vacancies_count < 0
            """
        ),
        (
            "Negative closing time",
            """
            SELECT COUNT(*)
            FROM marts.time_to_close_by_category
            WHERE avg_days_to_close < 0
               OR median_days_to_close < 0
            """
        ),

        # Marts: applications_per_vacancy metrics
        (
            "NULL applications_count",
            """
            SELECT COUNT(*)
            FROM marts.applications_per_vacancy
            WHERE applications_count IS NULL
            """
        ),
        (
            "Negative applications_count",
            """
            SELECT COUNT(*)
            FROM marts.applications_per_vacancy
            WHERE applications_count < 0
            """
        ),
        (
            "NULL vacancy IDs in applications_per_vacancy",
            """
            SELECT COUNT(*)
            FROM marts.applications_per_vacancy
            WHERE vacancy_id IS NULL
            """
        ),
    ]

    errors = []

    try:
        for name, query in checks:
            result = con.execute(query).fetchone()[0]

            if result == 0:
                print(f"PASS: {name}")
            else:
                print(f"FAIL: {name} ({result})")
                errors.append(name)

    finally:
        con.close()

    if errors:
        print(f"\nValidation failed: {len(errors)} check(s).")
        raise SystemExit(1)

    print("\nAll validation checks passed.")


if __name__ == "__main__":
    main()

