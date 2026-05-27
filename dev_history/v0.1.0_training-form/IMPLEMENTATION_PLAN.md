# Implementation Plan: График тренировочной формы (ATL / CTL / TSB)

## Stages

| # | Stage | Files/Modules | Depends on |
|---|---|---|---|
| 1 | Чистая функция расчёта ряда ATL/CTL/TSB | `analytics/metrics.py` | - |
| 2 | Сервисный метод чтения активностей + сборки ряда | `analytics/service.py` | 1 |
| 3 | HTTP-эндпоинт `training-form` | `api/analytics.py` | 2 |
| 4 | Backend-тесты (unit + integration) | `tests/test_analytics.py`, `tests/test_api.py` | 1, 3 |
| 5 | Frontend: типы + клиент API | `frontend/src/api.ts` | 3 |
| 6 | Frontend: страница графика + маршрут + навигация | `frontend/src/pages/TrainingForm.tsx`, `frontend/src/App.tsx` | 5 |

## Stage Details

### Stage 1: Чистая функция расчёта ряда
**Files:** `src/garmin_stat/analytics/metrics.py`
**Changes:** Добавить чистую функцию (без I/O), которая принимает активности и
диапазон дат и возвращает список точек ряда. Переиспользовать существующий
`_intensity_factor` (не дублировать формулу интенсивности).

Предлагаемая сигнатура и набросок:

```python
ATL_TAU_DAYS = 7
CTL_TAU_DAYS = 28
TRAINING_FORM_WARMUP_DAYS = 60
DEFAULT_TRAINING_FORM_DAYS = 90

@dataclass(frozen=True)
class TrainingFormPoint:
    date: date
    daily_load: float
    atl: float
    ctl: float
    tsb: float

def _activity_load(act: Any) -> float:
    minutes = (_get(act, "duration_s") or 0) / 60
    return minutes * _intensity_factor(_get(act, "avg_hr"))

def compute_training_form_series(
    activities: list[Any],
    window_start: date,
    window_end: date,
    warmup_days: int = TRAINING_FORM_WARMUP_DAYS,
) -> list[TrainingFormPoint]:
    """ATL/CTL/TSB по дням. activities должны покрывать [window_start - warmup_days .. window_end]."""
    # 1) дневная нагрузка: dict[date, float]
    daily: dict[date, float] = {}
    for act in activities:
        st = _get(act, "start_time")
        if st is None:
            continue
        d = st.date()
        daily[d] = daily.get(d, 0.0) + _activity_load(act)

    # 2) проход по дням от прогрева до конца окна, EMA с холодным стартом 0
    a_alpha, c_alpha = 1 / ATL_TAU_DAYS, 1 / CTL_TAU_DAYS
    atl = ctl = 0.0
    points: list[TrainingFormPoint] = []
    span = (window_end - (window_start - timedelta(days=warmup_days))).days
    start = window_start - timedelta(days=warmup_days)
    for i in range(span + 1):
        d = start + timedelta(days=i)
        load = daily.get(d, 0.0)
        atl = atl * (1 - a_alpha) + load * a_alpha
        ctl = ctl * (1 - c_alpha) + load * c_alpha
        if d >= window_start:
            atl_out = round(atl, 1)
            ctl_out = round(ctl, 1)
            points.append(TrainingFormPoint(
                date=d,
                daily_load=round(load, 1),
                atl=atl_out,
                ctl=ctl_out,
                tsb=round(ctl_out - atl_out, 1),
            ))
    return points
```

**Legacy cleanup:** None: no existing behavior is superseded in this stage.
**Efficiency note:** O(activities + days) — один проход группировки, один проход EMA;
без N+1 и без повторных полных проходов. Объём данных мал.
**Tests:** (в Stage 4)
**Done when:** функция возвращает корректный ряд; при пустом списке активностей
все точки нулевые; длина ряда = число дней в окне; публичный `tsb` считается как
`round(returned_ctl - returned_atl, 1)`.

### Stage 2: Сервисный метод
**Files:** `src/garmin_stat/analytics/service.py`
**Pattern to mirror:** `AnalyticsService.compute` — та же `self.session_factory()`
сессия и стиль выборки `select(Activity).where(...).order_by(...)`.
**Changes:** Добавить метод, который вычисляет диапазон, читает активности одной
выборкой (с учётом прогрева) и вызывает `compute_training_form_series`.

```python
def training_form(self, days: int, today: date | None = None) -> dict[str, Any]:
    # today инъектируется только тестами; эндпоинт всегда вызывает без него (date.today()).
    today = today or date.today()
    window_start = today - timedelta(days=days - 1)
    # Единый источник истины для прогрева: одна константа и для выборки, и для функции.
    fetch_from = window_start - timedelta(days=TRAINING_FORM_WARMUP_DAYS)
    with self.session_factory() as session:
        activities = list(session.scalars(
            select(Activity)
            .where(Activity.start_time >= datetime.combine(fetch_from, datetime.min.time()))
            .order_by(Activity.start_time)
        ))
    points = compute_training_form_series(
        activities, window_start, today, warmup_days=TRAINING_FORM_WARMUP_DAYS
    )
    return {
        "days": days,
        "points": [
            {"date": p.date.isoformat(), "daily_load": p.daily_load,
             "atl": p.atl, "ctl": p.ctl, "tsb": p.tsb}
            for p in points
        ],
    }
```

**Legacy cleanup:** None: no existing behavior is superseded in this stage.
**Efficiency note:** одна выборка из БД за расширенное окно; никаких per-day запросов.
**Single source of truth:** `fetch_from` и `warmup_days`, передаваемый в функцию,
оба вычисляются из одной константы `TRAINING_FORM_WARMUP_DAYS`. Сервис **обязан**
передавать её явно, а не полагаться на дефолт функции, чтобы выборка из БД и окно
прогрева EMA не могли разойтись.
**Tests:** (в Stage 4, через эндпоинт)
**Done when:** метод возвращает dict нужной формы; не использует кэш (ряд лёгкий,
кэширование вынесено в DEFERRED); `today` остаётся только тест-инъекцией.

### Stage 3: HTTP-эндпоинт
**Files:** `src/garmin_stat/api/analytics.py`
**Pattern to mirror:** существующий `get_analytics` в этом же файле (роутер,
`Depends(get_runtime)`); валидация `Query` — как `days: int = Query(30, ge=1, le=365)`
в `api/stats.py::recent_activities`.
**Changes:** Добавить маршрут на тот же `router` (prefix `/api/v1`):

```python
@router.get("/analytics/training-form")
def get_training_form(
    days: int = Query(90, ge=7, le=365),
    runtime: Runtime = Depends(get_runtime),
) -> dict:
    return runtime.analytics.training_form(days)
```

**Legacy cleanup:** None: no existing behavior is superseded in this stage.
Существующий `GET /api/v1/analytics` не трогаем.
**Efficiency note:** n/a (тонкий слой).
**Tests:** (в Stage 4)
**Done when:** `GET /api/v1/analytics/training-form` отвечает `200`; `days` вне
`7…365` → `422`.

### Stage 4: Backend-тесты
**Files:** `tests/test_analytics.py`, `tests/test_api.py`
**Pattern to mirror:**
- unit — стиль `tests/test_analytics.py` (прямой вызов чистых функций, хелперы
  `make_activity` из `conftest.py`);
- integration — фикстура `client_app` из `tests/test_api.py`: `httpx.AsyncClient`
  поверх `httpx.ASGITransport(app=create_app(runtime))`, `async def` тесты. В
  проекте **нет** `TestClient` — использовать существующий async-харнесс.
**Changes:**
- Unit (`test_analytics.py`): детерминированно проверить
  `compute_training_form_series` на синтетических активностях с **явными датами**
  (не зависят от `date.today()`).
- Integration (`test_api.py`): проверить эндпоинт через `client_app`; сеять
  активности **относительно `date.today()`** (как `test_recent_activities_endpoint`
  использует `datetime.now() - timedelta(...)`), проверять форму ответа и коды.
**Legacy cleanup:** None.
**Tests (unit, явные даты):**
- [ ] Пустой список активностей → все точки `daily_load/atl/ctl/tsb == 0`, длина = `days`.
- [ ] Один всплеск нагрузки → ATL растёт быстрее CTL; сразу после всплеска `tsb < 0`.
- [ ] После затухания нагрузки `tsb` уходит в плюс (форма восстанавливается).
- [ ] `tsb == round(ctl - atl, 1)` для каждой точки.
- [ ] Прогрев: точка на `window_start` уже имеет ненулевые ATL/CTL, если нагрузка
      была только в периоде прогрева (до окна).
**Tests (integration, через `client_app`, сидинг относительно `date.today()`):**
- [ ] Эндпоинт без параметров → `200`, `days==90`, `len(points)==90`, сортировка
      точек по дате по возрастанию.
- [ ] С активностью внутри окна → соответствующая точка имеет `daily_load > 0`.
- [ ] `days=5` и `days=400` → `422`.
**Done when:** все тесты зелёные; покрытие новой логики ≥ 80%.

### Stage 5: Frontend API
**Files:** `src/garmin_stat/frontend/src/api.ts`
**Pattern to mirror:** существующие интерфейсы и методы `api.*` (например
`recentActivities`) и `getJSON<T>`.
**Changes:**

```ts
export interface TrainingFormPoint {
  date: string;
  daily_load: number;
  atl: number;
  ctl: number;
  tsb: number;
}
export interface TrainingForm {
  days: number;
  points: TrainingFormPoint[];
}
// в объекте api:
trainingForm: (days = 90) =>
  getJSON<TrainingForm>(`/api/v1/analytics/training-form?days=${days}`),
```

**Legacy cleanup:** None.
**Tests:** покрывается e2e в Stage 6 (по необходимости).
**Done when:** типы и метод компилируются (`tsc -b`).

### Stage 6: Frontend страница + маршрут
**Files:** `src/garmin_stat/frontend/src/pages/TrainingForm.tsx`,
`src/garmin_stat/frontend/src/App.tsx`
**Pattern to mirror:** `pages/Stats.tsx` — структура `useEffect` + `useState`,
обёртка `<ResponsiveContainer>`, `data-testid` на контейнере графика; пустое
состояние — как в `Dashboard.tsx`.
**Changes:**
- `TrainingForm.tsx`: загрузка `api.trainingForm(90)`, рендер Recharts
  `ComposedChart`:
  - `<Line dataKey="ctl">` (фитнес), `<Line dataKey="atl">` (усталость) на левой оси;
  - `<Bar dataKey="tsb">` на правой оси (`yAxisId="form"`);
  - `<ReferenceLine y={0} yAxisId="form">` — граница «в форме / под нагрузкой»;
  - `<XAxis dataKey="date">`, `<Tooltip>`, `<Legend>`;
  - подписи на русском: «Форма (TSB)», «Фитнес (CTL)», «Усталость (ATL)».
  - компонент ведёт явную модель состояний:
    - `loading`: до завершения `api.trainingForm(90)` показывается отдельный
      блок загрузки с `data-testid="training-form-loading"`;
    - `error`: при reject/HTTP-ошибке показывается отдельный блок ошибки с
      `data-testid="training-form-error"`; ошибка запроса не маскируется под
      отсутствие активностей;
    - `empty`: пустое состояние показывается, когда **у каждой точки одновременно
      `daily_load === 0`, `atl === 0`, `ctl === 0` и `tsb === 0`**; `points`
      всегда длиной `days`, поэтому проверка идёт по содержимому, а не по длине.
      Empty-state — отдельный блок с `data-testid="training-form-empty"`;
    - `normal`: во всех остальных случаях, включая warmup-only данные с
      `daily_load === 0`, но ненулевыми ATL/CTL/TSB, показывается график.
  - `data-testid="training-form-chart"` на контейнере графика.
- `App.tsx`: добавить `<Route path="/training" element={<TrainingForm />} />` и
  ссылку `<Link to="/training">Форма</Link>` в навигацию.
**Legacy cleanup:** None.
**Efficiency note:** клиентских вычислений нет — ряд приходит готовым.
**Tests:**
- [ ] e2e-проверка: страница `/training` рендерит контейнер графика при
      ненулевых ATL/CTL/TSB.
- [ ] e2e или компонентная проверка: warmup-only данные с `daily_load === 0`, но
      ненулевыми ATL/CTL/TSB показывают график, а не empty-state.
- [ ] e2e или компонентная проверка: полностью нулевой ряд показывает
      `training-form-empty`.
- [ ] e2e или компонентная проверка: failed `api.trainingForm()` показывает
      `training-form-error`, а не empty-state.
**Done when:** `npm run build` проходит; страница открывается, график рисует три
серии и линию нуля; loading/error/empty/normal состояния корректны.

## Affected Files Summary

| File/Module | Action |
|---|---|
| `src/garmin_stat/analytics/metrics.py` | change (новая функция + константы + dataclass) |
| `src/garmin_stat/analytics/service.py` | change (новый метод + импорты) |
| `src/garmin_stat/api/analytics.py` | change (новый маршрут) |
| `tests/test_analytics.py` | change (unit-тесты) |
| `tests/test_api.py` | change (integration-тесты) |
| `src/garmin_stat/frontend/src/api.ts` | change (типы + метод) |
| `src/garmin_stat/frontend/src/pages/TrainingForm.tsx` | create |
| `src/garmin_stat/frontend/src/App.tsx` | change (маршрут + ссылка) |
| `README.md` | change (docs, после реализации) |
| `openspec/specs/health-analytics/spec.md` | change (docs, после реализации) |
| `openspec/specs/web-dashboard/spec.md` | change (docs, после реализации) |

## Explicitly Not Touched

- `GET /api/v1/analytics` и `AnalyticsService.compute` — без изменений.
- `training_load` / `recovery_score` / `sleep_quality_score` — без изменений
  (только переиспользуем `_intensity_factor`).
- Модели SQLAlchemy / alembic-миграции — без изменений.
- `analytics/cache.py` — не задействуем (кэш в DEFERRED).
- Страницы `Dashboard`, `Stats`, `Sleep` — без изменений (кроме навигации в `App.tsx`).

## Final Documentation Update

Решение принято (а не «при необходимости») — это живые спеки проекта, их держим в
синхроне с контрактом:

- Обновить `README.md` (раздел возможностей / эндпоинтов) — добавить
  `GET /api/v1/analytics/training-form` и страницу «Форма».
- Обновить `openspec/specs/health-analytics/spec.md` — описать новый
  публичный эндпоинт `training-form` и модель ATL/CTL/TSB.
- Обновить `openspec/specs/web-dashboard/spec.md` — описать новую страницу
  «Форма» в навигации и её состояния (нормальное / пустое).
