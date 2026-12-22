from pathlib import Path

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "hireflow.duckdb"
SQL_PATH = PROJECT_ROOT / "sql" / "marts.sql"


con = duckdb.connect(str(DB_PATH))

try:
    con.execute("BEGIN TRANSACTION")

    sql_query = SQL_PATH.read_text(encoding="utf-8")
    con.execute(sql_query)

    con.execute("COMMIT")

    print("Marts tables loaded successfully.")

except Exception:
    con.execute("ROLLBACK")
    raise

finally:
    con.close()
