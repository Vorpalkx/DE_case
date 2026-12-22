import logging
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
LOG_DIR = PROJECT_ROOT / "logs"
LOG_FILE = LOG_DIR / "pipeline.log"

SCRIPTS = [
    "extract/load_raw.py",
    "transform/load_staging.py",
    "transform/load_marts.py",
    "validate/validate_data.py"
]

def setup_logging():
    LOG_DIR.mkdir(exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )

def main():
    setup_logging()

    logging.info("ETL pipeline started")

    try:
        for script in SCRIPTS:
            logging.info("Starting %s", script)

            subprocess.run(
                [sys.executable, str(PROJECT_ROOT / script)],
                check=True,
                cwd=PROJECT_ROOT,
            )

            logging.info("Completed %s", script)

        logging.info("ETL pipeline completed successfully")

    except subprocess.CalledProcessError:
        logging.exception("ETL pipeline failed")
        raise

if __name__ == "__main__":
    main()
