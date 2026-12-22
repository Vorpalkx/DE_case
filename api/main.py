from pathlib import Path

import duckdb
from fastapi import FastAPI, Query


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "hireflow.duckdb"

app = FastAPI(
    title="HireFlow API",
    description="API for accessing HireFlow analytical marts",
    version="1.0.0",
)

def get_db_connection():
    return duckdb.connect(str(DB_PATH), read_only=True)

@app.get("/time-to-close")
def get_time_to_close(
    category: str | None = Query(default=None, min_length=1)
):
    con = get_db_connection()

    try:
        query = """
            SELECT
                category,
                avg_days_to_close,
                median_days_to_close,
                vacancies_count,
                median_days_to_hire
            FROM marts.time_to_close_by_category
        """

        if category:
            query += " WHERE category = ?"
            result = con.execute(query, [category]).fetchall()
        else:
            result = con.execute(query).fetchall()

        columns = [description[0] for description in con.description]

        return [
            dict(zip(columns, row))
            for row in result
        ]

    finally:
        con.close()

@app.get("/hiring-funnel")
def get_hiring_funnel(
    category: str | None = Query(default=None, min_length=1)
):
    con = get_db_connection()

    try:
        query = """
            SELECT
                category,
                response_count,
                viewed_count,
                interview_count,
                offer_count,
                hired_count,
                response_to_viewed_pct,
                viewed_to_interview_pct,
                interview_to_offer_pct,
                offer_to_hired_pct
            FROM marts.hiring_funnel_by_category
        """

        if category:
            query += " WHERE category = ?"
            result = con.execute(query, [category]).fetchall()
        else:
            result = con.execute(query).fetchall()

        columns = [description[0] for description in con.description]

        return [
            dict(zip(columns, row))
            for row in result
        ]

    finally:
        con.close()

@app.get("/applications-per-vacancy")
def get_applications_per_vacancy(
    category: str | None = Query(default=None, min_length=1)
):
    con = get_db_connection()

    try:
        query = """
            SELECT
                vacancy_id,
                title,
                category,
                applications_count,
                raw_applications_count
            FROM marts.applications_per_vacancy
        """

        if category:
            query += " WHERE category = ?"
            result = con.execute(query, [category]).fetchall()
        else:
            result = con.execute(query).fetchall()

        columns = [description[0] for description in con.description]

        return [
            dict(zip(columns, row))
            for row in result
        ]

    finally:
        con.close()
