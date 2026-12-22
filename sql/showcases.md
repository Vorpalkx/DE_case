# Витрины HireFlow

Ниже — точные значения по трём витринам: единица измерения периода, дата отсчёта,
поведение открытых (незавершённых) воронок в числителе и знаменателе, а также
крайние случаи. Все сведения подтверждены фактическим SQL витрин.

---

## 1. `marts.time_to_close_by_category` → `GET /time-to-close`

```sql
WHERE status IN ('closed', 'archived')
  AND published_at IS NOT NULL
  AND closed_at IS NOT NULL
  AND closed_at >= published_at
...
DATE_DIFF('day', published_at, closed_at) AS days_to_close
```

| Аспект | Точное значение |
|---|---|
| Единица периода | **Целые календарные дни** (`DATE_DIFF('day', ...)`). Не рабочие, не часы. `avg` и `median` приведены к `NUMERIC(10,2)`. |
| От какой даты | От `published_at` (дата публикации вакансии) до `closed_at` (дата фактического закрытия). **Не** дата отклика и **не** дата смены статуса кандидата — это длительность жизненного цикла вакансии. |
| Какие статусы участвуют | Только `closed` и `archived`. `open` исключён (и по `status`, и по `closed_at IS NOT NULL`). Прочие статусы (если были) отсекаются ещё в `staging.vacancies` (`status IN ('closed','archived','open')`). |
| Открытые вакансии | **Не попадают ни в числитель, ни в знаменатель.** `vacancies_count = COUNT(*)` по строкам `vacancy_closing_times` — это число закрытых/архивных вакансий с валидными датами. |
| Доп. фильтры качества | `closed_at >= published_at` — отсекает отрицательные длительности, но пропускает `0` (закрытие в день публикации → 0 дней идёт в статистику). `NULL` в любой из дат — отсекается. |
| Пустой результат | Если в категории нет ни одной валидной закрытой/архивной вакансии — категория в витрину не попадает (`GROUP BY` даёт только представленные категории). |

**Иллюстрация:**
- `vacancy_id = 1005` (`open`, `closed_at = NULL`) — **исключена**.
- `vacancy_id = 1001` (`archived`, `closed_at = 2025-09-05`) — **включена**.
- `vacancy_id = 1002` (`closed`, 17 дней) — **включена**.

---

## 2. `marts.hiring_funnel_by_category` → `GET /hiring-funnel`

```sql
MAX(CASE WHEN h.stage = 'response' THEN 1 ELSE 0 END) AS response, ...
SUM(CASE WHEN rejected = 1 AND viewed = 0 THEN 1 ELSE 0 END) AS rejected_after_response,
...
ROUND(100.0 * viewed_count /
      NULLIF(viewed_count + rejected_after_response, 0), 2) AS response_to_viewed_pct
```

| Аспект | Точное значение |
|---|---|
| Единица периода | **Периода нет вообще.** Витрина — накопленные счётчики (штук) и конверсии в процентах 0–100 с округлением до 2 знаков. Не «за месяц», не «за квартал», не «за N дней» — за всё время, что есть в `staging`. |
| От какой даты считается | **Ни от какой.** В SQL витрины нет ни одного упоминания дат: ни `applied_at`, ни `changed_at`. Ответ на вопрос «дата отклика или дата смены статуса?» — ни та, ни другая: **дата не используется**. |
| Как определяется стадия | `MAX(CASE WHEN h.stage = 'X' THEN 1 ELSE 0 END)` по всей истории отклика → признак «когда-либо достиг стадии X», а не «текущая стадия». |
| Открытые (in-flight) воронки в счётчиках | **Учитываются.** Отклик, который сейчас в процессе и уже достиг `viewed`, сидит в `response_count` и `viewed_count`. В `hired_count` — только дошедшие до `hired`. |
| Открытые (in-flight) воронки в знаменателе | **НЕ учитываются.** Знаменатель каждой конверсии — `next_stage_count + rejected_at_current_stage`, то есть только «разрешившиеся» исходы стадии: либо продвинулись дальше, либо получили отказ именно здесь. |

### Разбор знаменателя подробно

```
response_to_viewed_pct = viewed_count / (viewed_count + rejected_after_response)
```

где `rejected_after_response = (rejected = 1 AND viewed = 0)` — отклики, отклонённые, не дойдя до просмотра.

Отклик, который сейчас на стадии `response`, ещё не просмотрен и не отклонён: `response=1, viewed=0, rejected=0` → в `rejected_after_response` не попадает → **в знаменатель не входит**.

Аналогично для остальных переходов:
- `viewed_to_interview_pct = interview_count / (interview_count + rejected_after_viewed)`, где `rejected_after_viewed = (rejected=1 AND viewed=1 AND interview=0)`, и т.д.

### Числовой пример (100 откликов в категории)

| Что | Кол-во |
|---|---|
| Достигли `response` | 100 |
| Достигли `viewed` | 60 |
| Достигли `interview` | 30 |
| Достигли `offer` | 10 |
| `hired` | 5 |
| Отклонены на `response` (`rejected`, `viewed=0`) | 15 |
| Отклонены после `viewed` (`rejected`, `viewed=1`, `interview=0`) | 10 |
| Отклонены после `interview` (`rejected`, `interview=1`, `offer=0`) | 20 |
| Отклонены после `offer` (`rejected`, `offer=1`, `hired=0`) | 5 |
| Зависли на `response` (in-flight) | 25 |
| Зависли на `viewed` (in-flight) | 20 |

**Конверсии:**

- `response_to_viewed_pct = 60 / (60 + 15) = 80.00` — 25 «зависших на response» в знаменатель **не входят**.
- `viewed_to_interview_pct = 30 / (30 + 10) = 75.00` — 20 «зависших на viewed» **не входят**.
- `interview_to_offer_pct = 10 / (10 + 20) = 33.33`
- `offer_to_hired_pct = 5 / (5 + 5) = 50.00`

### Крайние случаи

- **`NULLIF(..., 0)` → `NULL` в JSON.** Если в категории знаменатель = 0 (например, все отклики зависли на `response`: `viewed_count = 0` и `rejected_after_response = 0`), поле конверсии вернётся как `null`, а не `0` и не ошибка.
- **Открытые вакансии (`status = 'open'`).** `staging.vacancies` включает `open`, поэтому отклики на открытые вакансии попадают в воронку. Это уже не допущение — это видно из SQL (`staging.vacancies` фильтрует `status IN ('closed','archived','open')`, а витрина по статусу вакансии не фильтрует).
- **Отклонение без `response`.** Если в истории отклика есть `rejected`, но нет `response`, то `rejected_after_response = 1`, а `response_count` его не считает → знаменатель может превышать числитель, `response_to_viewed_pct < 100` даже при `viewed_count = 0` (даст `0.00`, не `NULL`, т.к. знаменатель ≠ 0). Данные, скорее всего, такого не содержат, но инвариант стоит проверить.
- **`rejected=1` и `hired=1` одновременно** — не попадёт ни в один `rejected_after_*`, но попадёт в `hired_count`. Аномалия данных.
- **`ORDER BY category`** — в отличие от двух других витрин, здесь порядок детерминирован.

---

## 3. `marts.applications_per_vacancy` → `GET /applications-per-vacancy`

```sql
COUNT(a.application_id) AS applications_count
FROM staging.vacancies v
LEFT JOIN staging.applications a ON v.vacancy_id = a.vacancy_id
GROUP BY v.vacancy_id, v.title, v.category
```

| Аспект | Точное значение |
|---|---|
| Единица периода | **Периода нет** — это снимок количества (штук). Не «в день», не «за месяц». |
| От какой даты считается | **Ни от какой.** В SQL нет дат, кроме `GROUP BY`. `applications_count = COUNT(a.application_id)` за всё время. `applied_at`/`changed_at` не используются. |
| Открытые вакансии | **Включены** (`staging.vacancies` содержит `open`). Вакансия 1005 (`open`) попадёт в выдачу со своим числом откликов (или 0). |
| Открытые (in-flight) отклики | **Включены** — считаются все отклики независимо от стадии и исхода. |
| Вакансии без откликов | **Включены с `applications_count = 0`** (благодаря `LEFT JOIN`). Это отличается от `time_to_close`, где вакансии без закрытия вообще не появляются. |
| Дубли `vacancy_id` | Устранены в `staging.vacancies`: `batch1` исключает `vacancy_id`, присутствующие в `batch2` (`NOT EXISTS ... b2.vacancy_id = batch1.vacancy_id`). Двойного вклада в `applications_count` из-за дублей между батчами не будет. |
| Порядок строк | Не определён (`ORDER BY` в витрине нет). |