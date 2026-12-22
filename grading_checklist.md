# Grading checklist — HireFlow

Матрица критериев приёмки. Каждый пункт — «да/нет» с доказательством (файл, команда, вывод).

## 1. Бизнес-задача и данные

| # | Критерий | Как проверить | Вес |
|---|---|---|---|
| 1.1 | Бизнес-проблема сформулирована (зачем три витрины) | README, раздел «Бизнес-проблема» | must |
| 1.2 | Источники данных перечислены (5 файлов, 3 формата) | README + `load_raw.py` | must |
| 1.3 | Модель данных описана (raw / staging / marts) | README + SQL-файлы | must |
| 1.4 | Семантика каждой витрины задокументирована: единица периода, от какой даты, что с in-flight | README «Семантика витрин» | must |
| 1.5 | Известные аномалии данных зафиксированы (дубли ID, будущие даты, отрицательные зарплаты) | README «Риски» / known issues | should |

## 2. Конвейер

| # | Критерий | Как проверить | Вес |
|---|---|---|---|
| 2.1 | `load_raw.py` загружает все 5 источников в `raw.*` одной транзакцией | запуск, `SELECT COUNT(*) FROM raw.*` | must |
| 2.2 | `load_staging.py` выполняет 5 SQL-файлов в правильном порядке | `SQL_FILES` + лог `Executed: ...` | must |
| 2.3 | `load_marts.py` собирает 3 витрины | `SELECT table_name FROM information_schema.tables WHERE table_schema='marts'` | must |
| 2.4 | `validate_data.py` проходит без ошибок | `python validate/validate_data.py` → `All validation checks passed` | must |
| 2.5 | `main.py` (оркестратор) запускает все 4 шага, логирует в файл и stdout | `python main.py`, `logs/pipeline.log` | must |
| 2.6 | Пайплайн идемпотентен: повторный запуск не ломает данные | запустить дважды, сравнить счётчики | must |
| 2.7 | При падении шага пайплайн останавливается с ненулевым кодом | искусственно сломать SQL, `echo $?` ≠ 0 | must |
| 2.8 | Транзакции откатываются при ошибке (staging не остаётся частично собранным) | сломать 4-й SQL, проверить staging | should |

## 3. Нормализация и качество данных

| # | Критерий | Как проверить | Вес |
|---|---|---|---|
| 3.1 | Зарплаты приведены к числам (CSV — парсинг строки, JSON — структура) | `DESCRIBE staging.vacancies` | must |
| 3.2 | Отрицательные зарплаты исправлены (`ABS` / снятие минуса) | `SELECT MIN(salary_min) FROM staging.vacancies` ≥ 0 | must |
| 3.3 | Дубли `vacancy_id` между батчами устранены (приоритет batch2) | `COUNT(*) - COUNT(DISTINCT vacancy_id) = 0` | must |
| 3.4 | Нестандартные статусы отсеяны (`status IN ('closed','archived','open')`) | `SELECT DISTINCT status FROM staging.vacancies` | must |
| 3.5 | «Сироты» отсеяны (отклики без кандидата/вакансии, вакансии без работодателя) | проверки в `validate_data.py` = 0 | must |
| 3.6 | Отклики с событиями «из будущего» отсеяны (`changed_at < applied_at`) | проверка в `validate_data.py` | should |
| 3.7 | `application_stage_history` развёрнута из `stage_history` | `SELECT COUNT(*) FROM staging.application_stage_history` > 0 | must |

## 4. Витрины

| # | Критерий | Как проверить | Вес |
|---|---|---|---|
| 4.1 | `time_to_close_by_category`: только `closed`/`archived`, `closed_at >= published_at`, `DATE_DIFF('day', ...)` | SQL витрины + выборочная сверка | must |
| 4.2 | `time_to_close_by_category`: открытые вакансии не участвуют ни в числителе, ни в знаменателе | `vacancies_count` = число закрытых/архивных | must |
| 4.3 | `hiring_funnel_by_category`: стадия = «когда-либо достиг», не «сейчас находится» | SQL (`MAX(CASE WHEN ...)`) | must |
| 4.4 | `hiring_funnel_by_category`: знаменатель конверсии = `next_stage + rejected_at_current`, in-flight исключены | SQL + ручной пример | must |
| 4.5 | `hiring_funnel_by_category`: `NULLIF(...,0)` защищает от деления на ноль (→ `null` в JSON) | запрос по категории с нулевым знаменателем | should |
| 4.6 | `applications_per_vacancy`: `LEFT JOIN` → вакансии без откликов с `0` | `SELECT COUNT(*) ... WHERE applications_count = 0` | must |
| 4.7 | `applications_per_vacancy`: открытые вакансии участвуют | вакансия `1005` (`open`) в выдаче | must |
| 4.8 | Инварианты воронки: `viewed ≤ response`, `interview ≤ viewed`, `offer ≤ interview`, `hired ≤ offer` | запрос в `validate_data.py` | must |
| 4.9 | Проценты в `[0,100]`, счётчики не отрицательные и не NULL | `validate_data.py` | must |
| 4.10 | Множества категорий/вакансий в витринах совпадают со staging | `validate_data.py` (missing/extra) | must |

## 5. API

| # | Критерий | Как проверить | Вес |
|---|---|---|---|
| 5.1 | Три эндпоинта: `/time-to-close`, `/hiring-funnel`, `/applications-per-vacancy` | `curl` каждого → 200 + JSON | must |
| 5.2 | Фильтр `category` работает (точное совпадение, регистрозависимый) | `?category=HR` vs `?category=hr` (→ `[]`) | must |
| 5.3 | Пустая строка `?category=` → `422` | `curl -i` | must |
| 5.4 | Несуществующая категория → `[]`, не 404 | `curl` | must |
| 5.5 | Ответ всегда массив словарей, даже для одной строки | `curl` | must |
| 5.6 | SQL-инъекция невозможна (параметризованный запрос `?`) | `?category=' OR 1=1 --` → `[]` | must |
| 5.7 | Соединение с БД открывается на запрос и закрывается в `finally` | код `main.py` | must |
| 5.8 | Swagger доступен на `/docs` | браузер / `curl` | should |
| 5.9 | `read_only=True` — API не может писать в БД | код `get_db_connection` | must |

## 6. Инфраструктура и эксплуатация

| # | Критерий | Как проверить | Вес |
|---|---|---|---|
| 6.1 | README пайплайна: запуск, настройка, сбой, бэкап/восстановление | файл README | must |
| 6.2 | README API: эндпоинты, параметры, примеры запросов/ответов, коды | файл README | must |
| 6.3 | Бэкап: `EXPORT DATABASE` создаёт директорию с Parquet + `schema.sql` | запуск команды | must |
| 6.4 | Восстановление: `IMPORT DATABASE` возвращает данные, API отдаёт те же значения | сравнить до/после | must |
| 6.5 | Инструкция «что делать при сбое» (IOException, 500, writer-лок) | README пайплайна §4 | should |
| 6.6 | Обоснование выбора DuckDB (объём, нагрузка, один писатель) | README / разбор кейса | should |
| 6.7 | Сценарий роста («сотни миллионов в день») — описан план миграции | разбор кейса | nice |
| 6.8 | Известные ограничения зафиксированы (нет таймаутов, ретраев, ротации логов, пагинации) | README | should |

## 7. Код и воспроизводимость

| # | Критерий | Как проверить | Вес |
|---|---|---|---|
| 7.1 | Все SQL-файлы идемпотентны (`CREATE OR REPLACE`) | grep по `sql/` | must |
| 7.2 | Пути относительные от `PROJECT_ROOT`, работают из любой директории запуска | `cwd=PROJECT_ROOT` в оркестраторе | must |
| 7.3 | Нет «магических» констант в SQL (категории/статусы — явными списками) | ревью SQL | should |
| 7.4 | Логи пишутся в файл и stdout, формат единообразный | `logs/pipeline.log` | must |
| 7.5 | Ошибки не глотаются (`except ... raise`, `check=True`) | код | must |

## 8. Итоговый прогон (smoke)

| # | Шаг | Ожидание |
|---|---|---|
| 8.1 | `python main.py` | exit 0, `ETL pipeline completed successfully` |
| 8.2 | `python validate/validate_data.py` | exit 0, `All validation checks passed` |
| 8.3 | `uvicorn main:app` | старт без ошибок |
| 8.4 | `curl` трёх эндпоинтов | 200, непустой JSON |
| 8.5 | `EXPORT DATABASE` → удалить БД → `IMPORT DATABASE` → `curl` | те же данные |
| 8.6 | Повторный `python main.py` | exit 0, счётчики не изменились |

## Легенда

- **must** — без этого кейс не принимается.
- **should** — существенно, но не блокирует.
- **nice** — плюс к качеству.