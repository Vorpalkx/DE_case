from pathlib import Path

import duckdb


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "hireflow.duckdb"
SQL_DIR = PROJECT_ROOT / "sql"

# SQL execution order
SQL_FILES = [
    "employers_raw_to_staging.sql",
    "candidates_raw_for_staging.sql",
    "vacancies_raw_for_staging.sql",
    "applications_raw_for_staging.sql",
    "create_application_stage_history.sql",
]


con = duckdb.connect(str(DB_PATH))

try:
    con.execute("BEGIN TRANSACTION")

    for filename in SQL_FILES:
        sql_path = SQL_DIR / filename
        sql_query = sql_path.read_text(encoding="utf-8")

        con.execute(sql_query)

        print(f"Executed: {filename}")

    con.execute("COMMIT")
    print("Staging tables loaded successfully.")

except Exception:
    con.execute("ROLLBACK")
    raise

finally:
    con.close()

