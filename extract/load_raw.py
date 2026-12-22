import duckdb

con = duckdb.connect("data/hireflow.duckdb")

try:
    con.execute("BEGIN TRANSACTION")

    # CSV sources
    con.execute("""
        CREATE OR REPLACE TABLE raw.employers AS
        SELECT *
        FROM read_csv_auto('data/employers.csv')
    """)

    con.execute("""
        CREATE OR REPLACE TABLE raw.vacancies_batch1 AS
        SELECT *
        FROM read_csv_auto('data/vacancies_batch1.csv')
    """)

    con.execute("""
        CREATE OR REPLACE TABLE raw.candidates AS
        SELECT *
        FROM read_csv_auto('data/candidates.csv')
    """)

    # JSON source
    con.execute("""
        CREATE OR REPLACE TABLE raw.vacancies_batch2 AS
        SELECT *
        FROM read_json_auto('data/vacancies_batch2.json')
    """)

    # JSONL source
    con.execute("""
        CREATE OR REPLACE TABLE raw.applications AS
        SELECT *
        FROM read_json_auto(
            'data/applications.jsonl',
            format = 'newline_delimited'
        )
    """)

    con.execute("COMMIT")

    print("Raw tables loaded successfully.")

except Exception:
    con.execute("ROLLBACK")
    raise

finally:
    con.close()
