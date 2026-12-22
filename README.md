# Руководство по эксплуатации HireFlow

**Пайплайн:** `raw.*` → `staging.*` → `marts.*` (DuckDB) → FastAPI (`main.py`)

---

## 1. Запуск

### Пересборка витрин

```bash
python - <<'PY'
import duckdb, pathlib
con = duckdb.connect("data/hireflow.duckdb")
for f in [
    "sql/employers_raw_to_staging.sql",
    "sql/candidates_raw_to_staging.sql",
    "sql/vacancies_raw_for_staging.sql",
    "sql/applications_raw_for_staging.sql",
    "sql/create_application_stage_history.sql",
    "sql/marts.sql",
]:
    con.execute(pathlib.Path(f).read_text()); print("applied", f)
con.close()
PY
```

> Все скрипты идемпотентны (`CREATE OR REPLACE TABLE`) — повторный прогон безопасен.

### Запуск API

```bash
uvicorn main:app --host 127.0.0.1 --port 8000
```

**Проверка:** `curl http://127.0.0.1:8000/time-to-close` → `200` и JSON-массив. **Swagger:** `/docs`.

### Загрузка raw (если нужно)

```python
con.execute("CREATE OR REPLACE TABLE raw.vacancies_batch1 AS SELECT * FROM read_csv_auto('vacancies_batch1.csv')")
con.execute("CREATE OR REPLACE TABLE raw.vacancies_batch2 AS SELECT * FROM read_json_auto('vacancies_batch2.json')")
# raw.applications, raw.candidates, raw.employers — аналогично
```

---

## 2. Настройка

| Параметр | Где | По умолчанию |
|---|---|---|
| Путь к БД | `main.py`: `PROJECT_ROOT / "data" / "hireflow.duckdb"` | `<project_root>/data/hireflow.duckdb` |
| Хост/порт | аргументы `uvicorn` | `127.0.0.1:8000` |
| Режим БД | `get_db_connection()` | `read_only=True` |

`PROJECT_ROOT = Path(__file__).resolve().parents[1]` — при переносе `main.py` путь поменяется. Рекомендуемая правка:

```python
import os
DB_PATH = Path(os.getenv("HIREFLOW_DB", PROJECT_ROOT / "data" / "hireflow.duckdb"))
```

Запуск:

```bash
HIREFLOW_DB=/srv/hireflow/hireflow.duckdb uvicorn main:app
```

---

## 3. Что делать при сбое

### API не стартует / `duckdb.IOException`

- **Файл БД не найден** → проверить `ls -l data/hireflow.duckdb`; если нет — восстановить из бэкапа (§5).
- **БД заблокирована** → DuckDB не допускает «писатель + читатель» к одному файлу. Дождаться окончания пересборки или пересобирать в отдельный файл (§4.3). API открывает `read_only=True`, но writer всё равно блокирует.
- **Права** → `chmod 644 data/hireflow.duckdb`.

### 500 на эндпоинте

Признак отсутствующей/повреждённой витрины (`Catalog Error: ... does not exist`).

Проверить наличие:

```bash
duckdb data/hireflow.duckdb -c "SELECT table_name FROM information_schema.tables WHERE table_schema='marts'"
```

Должно быть три: `time_to_close_by_category`, `hiring_funnel_by_category`, `applications_per_vacancy`.

- Нет какой-то — пересобрать `marts.sql` (§2). Если падает — смотреть `staging.*` (§4.4).

### Сбой во время пересборки

`CREATE OR REPLACE TABLE` атомарен на уровне таблицы, но не всего скрипта: упал шаг 4 — шаги 1–3 уже применились.

- **Быстрая:** устранить причину, прогнать заново с шага 1 (идемпотентно).
- **Безопасная:** пересобирать в отдельный файл и подменить:

```bash
cp data/hireflow.duckdb data/hireflow.duckdb.new
# прогнать SQL против .new
mv data/hireflow.duckdb.new data/hireflow.duckdb   # атомарно
```

> API на это время остановить (writer-лок) либо перезапустить после подмены.

### Витрина собралась, но цифры «не те»

Проверить `staging.*`:

```bash
duckdb data/hireflow.duckdb -c "
  SELECT 'vacancies' t, COUNT(*) n FROM staging.vacancies
  UNION ALL SELECT 'applications', COUNT(*) FROM staging.applications
  UNION ALL SELECT 'stage_history', COUNT(*) FROM staging.application_stage_history
"
```

**Типичные причины:**

- `staging.applications` резко просел → сработал фильтр `NOT EXISTS (... changed_at < applied_at)`; проверить `raw.applications.stage_history` на события «из будущего».
- `staging.vacancies` потерял строки → фильтр `status IN ('closed','archived','open')` отсекает нестандартные статусы.
- Дубли `vacancy_id` между батчами устранены (`batch1` исключает ID из `batch2`) — если ожидалось иное, править `vacancies_raw_for_staging.sql`.

### Чего не делать

- ❌ Не пересобирать, пока API читает тот же файл (writer-лок).
- ❌ Не редактировать `data/hireflow.duckdb` «на горячую».
- ❌ Не удалять `raw.*` — без них восстановление не даст воспроизводимости.

---

## 4. Резервное копирование и восстановление

Объём небольшой — достаточно экспорта в Parquet/CSV.

### Бэкап

**Полный (raw + staging + marts):**

```bash
mkdir -p backups; STAMP=$(date +%Y%m%d-%H%M%S)
duckdb data/hireflow.duckdb -c "EXPORT DATABASE 'backups/${STAMP}' (FORMAT PARQUET)"
```

Создаёт директорию с подкаталогами по схемам и `schema.sql` — достаточно для полного восстановления.

**Только витрины:**

```bash
duckdb data/hireflow.duckdb -c "
  COPY (SELECT * FROM marts.time_to_close_by_category) TO 'backups/${STAMP}_time_to_close.parquet' (FORMAT PARQUET);
  COPY (SELECT * FROM marts.hiring_funnel_by_category) TO 'backups/${STAMP}_hiring_funnel.parquet' (FORMAT PARQUET);
  COPY (SELECT * FROM marts.applications_per_vacancy)  TO 'backups/${STAMP}_applications_per_vacancy.parquet' (FORMAT PARQUET);
"
```

**Файл БД целиком** (API остановить):

```bash
cp data/hireflow.duckdb "backups/hireflow_${STAMP}.duckdb"
```

### Восстановление

**Из `EXPORT DATABASE`:**

```bash
duckdb data/hireflow.duckdb -c "IMPORT DATABASE 'backups/${STAMP}'"
```

Пересоздаёт таблицы по `schema.sql` и заливает Parquet. Если целевая БД уже есть, таблицы перезапишутся; при необходимости удалить старый файл.

**Из Parquet-витрин:**

```bash
duckdb data/hireflow.duckdb -c "
  CREATE OR REPLACE TABLE marts.time_to_close_by_category AS SELECT * FROM 'backups/${STAMP}_time_to_close.parquet';
  CREATE OR REPLACE TABLE marts.hiring_funnel_by_category AS SELECT * FROM 'backups/${STAMP}_hiring_funnel.parquet';
  CREATE OR REPLACE TABLE marts.applications_per_vacancy  AS SELECT * FROM 'backups/${STAMP}_applications_per_vacancy.parquet';
"
```

**Из файла БД** (API остановить):

```bash
mv data/hireflow.duckdb data/hireflow.duckdb.broken
cp backups/hireflow_${STAMP}.duckdb data/hireflow.duckdb
```

Затем запустить API.

### Проверка

```bash
curl -s http://127.0.0.1:8000/time-to-close | head -c 300; echo
curl -s "http://127.0.0.1:8000/hiring-funnel?category=HR" | head -c 300; echo
```

Ожидается `200` и непустой массив. Плюс инварианты:

```bash
duckdb data/hireflow.duckdb -c "
  SELECT 'viewed>response', COUNT(*) FROM marts.hiring_funnel_by_category WHERE viewed_count > response_count
  UNION ALL SELECT 'interview>viewed', COUNT(*) FROM marts.hiring_funnel_by_category WHERE interview_count > viewed_count
  UNION ALL SELECT 'negative_days', COUNT(*) FROM marts.time_to_close_by_category WHERE avg_days_to_close < 0
"
```

Все три — `0`.