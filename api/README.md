# FastAPI-сервис для доступа к аналитическим витринам (marts) проекта HireFlow

Работает поверх DuckDB-файла `data/hireflow.duckdb` в режиме только чтение.

## Запуск

```bash
# из директории, где лежит main.py (или укажите путь к модулю)
uvicorn main:app --reload
```

Сервис будет доступен по адресу http://127.0.0.1:8000

- **Swagger UI:** http://127.0.0.1:8000/docs
- **OpenAPI-схема:** http://127.0.0.1:8000/openapi.json

Путь к БД вычисляется относительно `main.py`: `PROJECT_ROOT = parents[1]`, файл ожидается в `<project_root>/data/hireflow.duckdb`.

## Общие соглашения

| Параметр | Значение |
|---|---|
| Базовый URL | http://127.0.0.1:8000 |
| Формат ответа | `application/json` |
| Тип ответа | Всегда массив объектов (даже если найдена одна строка) |
| Фильтр `category` | Необязательный, точное совпадение строки, регистрозависимый |
| Пустой результат | `[]` (не 404) |
| Порядок строк | Не гарантируется |
| Соединение с БД | Открывается на запрос и закрывается в `finally` |

### Доступные категории

> Продажи, Поддержка, Разработка, HR, Маркетинг, Производство, Логистика

> ⚠️ Фильтр `category` сравнивает строку как есть. Значение `?category=продажи` не совпадёт с `Продажи` и вернёт `[]`.

## Валидация параметров

`category` объявлен как `Query(default=None, min_length=1)`. Пустая строка (`?category=`) приводит к `422 Unprocessable Entity`:

```json
{
  "detail": [
    {
      "type": "string_too_short",
      "loc": ["query", "category"],
      "msg": "String should have at least 1 character",
      "input": "",
      "ctx": {"min_length": 1}
    }
  ]
}
```

## Эндпоинты

### 1. `GET /time-to-close`

Среднее и медианное время закрытия вакансии по категориям + количество вакансий.

**Источник:** `marts.time_to_close_by_category`

**Query-параметры:**

| Имя | Тип | Обязателен | Описание |
|---|---|---|---|
| `category` | string | нет | Фильтр по категории (≥ 1 символа) |

**Поля ответа:**

| Поле | Тип | Описание |
|---|---|---|
| `category` | string | Категория вакансии |
| `avg_days_to_close` | number | Среднее число дней от `published_at` до `closed_at` |
| `median_days_to_close` | number | Медиана числа дней до закрытия |
| `vacancies_count` | integer | Количество вакансий в категории |

**Пример запроса (без фильтра):**

```bash
curl "http://127.0.0.1:8000/time-to-close"
```

**Пример ответа** (фрагмент, значения иллюстративные):

```json
[
  {
    "category": "HR",
    "avg_days_to_close": 26.0,
    "median_days_to_close": 25.0,
    "vacancies_count": 22
  },
  {
    "category": "Продажи",
    "avg_days_to_close": 31.4,
    "median_days_to_close": 24.0,
    "vacancies_count": 87
  }
]
```

**Пример запроса (с фильтром):**

```bash
curl "http://127.0.0.1:8000/time-to-close?category=HR"
```

**Пример ответа:**

```json
[
  {
    "category": "HR",
    "avg_days_to_close": 26.0,
    "median_days_to_close": 25.0,
    "vacancies_count": 22
  }
]
```

**Пример ответа для несуществующей категории:**

```bash
curl "http://127.0.0.1:8000/time-to-close?category=Несуществующая"
```

```json
[]
```

### 2. `GET /hiring-funnel`

Воронка найма по категориям: количество откликов, просмотров, интервью, офферов и наймов, а также конверсии между этапами.

**Источник:** `marts.hiring_funnel_by_category`

**Query-параметры:**

| Имя | Тип | Обязателен | Описание |
|---|---|---|---|
| `category` | string | нет | Фильтр по категории (≥ 1 символа) |

**Поля ответа:**

| Поле | Тип | Описание |
|---|---|---|
| `category` | string | Категория |
| `response_count` | integer | Кол-во откликов |
| `viewed_count` | integer | Кол-во просмотренных откликов |
| `interview_count` | integer | Кол-во приглашений на интервью |
| `offer_count` | integer | Кол-во офферов |
| `hired_count` | integer | Кол-во наймов |
| `response_to_viewed_pct` | number | Конверсия «отклик → просмотр», % |
| `viewed_to_interview_pct` | number | Конверсия «просмотр → интервью», % |
| `interview_to_offer_pct` | number | Конверсия «интервью → оффер», % |
| `offer_to_hired_pct` | number | Конверсия «оффер → найм», % |

**Пример запроса:**

```bash
curl "http://127.0.0.1:8000/hiring-funnel?category=Разработка"
```

**Пример ответа** (значения иллюстративные):

```json
[
  {
    "category": "Разработка",
    "response_count": 5420,
    "viewed_count": 3910,
    "interview_count": 1180,
    "offer_count": 240,
    "hired_count": 156,
    "response_to_viewed_pct": 72.14,
    "viewed_to_interview_pct": 30.18,
    "interview_to_offer_pct": 20.34,
    "offer_to_hired_pct": 65.0
  }
]
```

### 3. `GET /applications-per-vacancy`

Количество откликов на каждую конкретную вакансию.

**Источник:** `marts.applications_per_vacancy`

**Query-параметры:**

| Имя | Тип | Обязателен | Описание |
|---|---|---|---|
| `category` | string | нет | Фильтр по категории (≥ 1 символа) |

**Поля ответа:**

| Поле | Тип | Описание |
|---|---|---|
| `vacancy_id` | integer | Идентификатор вакансии |
| `title` | string | Название вакансии |
| `category` | string | Категория |
| `applications_count` | integer | Количество откликов |

**Пример запроса (конкретная категория):**

```bash
curl "http://127.0.0.1:8000/applications-per-vacancy?category=Продажи"
```

**Пример ответа** (фрагмент, значения иллюстративные):

```json
[
  {
    "vacancy_id": 1001,
    "title": "Торговый представитель",
    "category": "Продажи",
    "applications_count": 48
  },
  {
    "vacancy_id": 1008,
    "title": "Менеджер по продажам",
    "category": "Продажи",
    "applications_count": 31
  },
  {
    "vacancy_id": 1027,
    "title": "Торговый представитель",
    "category": "Продажи",
    "applications_count": 22
  }
]
```

**Пример запроса (без фильтра — все вакансии):**

```bash
curl "http://127.0.0.1:8000/applications-per-vacancy"
```

Возвращает массив по всем вакансиям всех категорий. Ответ может быть большим — рекомендуется фильтровать по `category`.

## Справочник кодов ответа

| Код | Ситуация |
|---|---|
| `200 OK` | Успешный запрос (включая пустой результат `[]`) |
| `422 Unprocessable Entity` | Некорректный `category` (например, пустая строка) |
| `500 Internal Server Error` | Ошибка чтения БД (файл не найден, повреждён, нет прав) |