# garmin-stat

Self-hosted дашборд здоровья на данных Garmin Connect: синхронизация активностей и
сна, аналитика (качество сна, тренировочная нагрузка, восстановление, тренды),
рекомендации на основе правил, обнаружение аномалий и расширяемость через плагины.

## Возможности

- Синхронизация активностей и сна из Garmin Connect (через библиотеку `garminconnect`,
  нативный mobile SSO с поддержкой MFA; `garth` устарела и не используется)
- Аналитика по запросу с кэшированием: оценка сна, 7-дневная тренировочная нагрузка,
  оценка восстановления, 30-дневные тренды
- График тренировочной формы ATL / CTL / TSB по дневной нагрузке с прогревом EMA
- Рекомендации (дефицит сна, скачок нагрузки, серия низкого восстановления) с историей
- Обнаружение аномалий по z-оценке относительно собственного базового уровня
- Веб-дашборд (React) со статистикой, графиками и рекомендациями
- Система плагинов: уведомления (встроенный Telegram-плагин), детекторы, интеграции

## Установка

```bash
pip install -e .            # + ".[dev]" для тестов
alembic upgrade head        # создать схему SQLite
```

## Первый запуск

```bash
garmin-stat auth            # логин в Garmin Connect (спросит email/пароль и MFA-код)
garmin-stat sync            # первая синхронизация (по умолчанию 90 дней истории)
garmin-stat serve           # веб-сервер + планировщик на http://127.0.0.1:8000
```

Догрузка более раннего периода (backfill):

```bash
garmin-stat sync --start 2025-01-01 --end 2025-03-31
```

## Конфигурация

Настройки читаются из переменных окружения и файла `.env` (см. `.env.example`):

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `GARMIN_HISTORY_DAYS` | `90` | Глубина начальной синхронизации |
| `SYNC_INTERVAL_MINUTES` | `60` | Интервал автосинхронизации |
| `DB_PATH` | `~/.garminconnect/garmin_stat.db` | Путь к SQLite |
| `TELEGRAM_BOT_TOKEN` | — | Токен бота для уведомлений |
| `TELEGRAM_CHAT_ID` | — | Chat ID для уведомлений |
| `API_TOKEN` | — | Токен доступа к API (Bearer/X-API-Token) |
| `GARMIN_STAT_CONFIG` | — | Файл конфигурации плагинов (TOML/JSON) |

> **Безопасность:** по умолчанию сервер слушает `127.0.0.1`. При публикации наружу
> (`--host 0.0.0.0`) обязательно задайте `API_TOKEN` — иначе данные здоровья и запуск
> синхронизации будут доступны без аутентификации. CLI предупредит об этом при старте.

## Docker (compose)

Сборка и запуск без локальной установки Python/Node — фронтенд собирается внутри
образа, бэкенд устанавливается и отдаёт статику.

```bash
# (опционально) задать настройки — compose сам подхватит .env
cp .env.example .env

docker compose build          # multi-stage: сборка фронтенда -> Python runtime
docker compose run --rm app garmin-stat auth   # интерактивно: логин + MFA-код
docker compose up -d          # дашборд на http://localhost:8000
```

Данные сохраняются в именованных томах: `garmin-data` (SQLite, `/data`) и
`garmin-tokens` (токены Garmin, `/root/.garminconnect`).

Ручная/догрузочная синхронизация в контейнере:

```bash
docker compose run --rm app garmin-stat sync
docker compose run --rm app garmin-stat sync --start 2025-01-01 --end 2025-03-31
```

> Контейнер слушает `0.0.0.0:8000`. Так как порт публикуется наружу, задайте
> `API_TOKEN` в `.env` — иначе API будет доступен без аутентификации.

## Фронтенд

```bash
cd src/garmin_stat/frontend
npm install
npm run build       # собирает dist/, который отдаёт FastAPI из корня "/"
npm run dev         # дев-сервер с проксированием /api на бэкенд
npm run test:e2e    # E2E-тесты (Playwright)
```

Основные страницы: `/` (дашборд), `/stats` (активность), `/sleep` (сон),
`/training` (форма ATL / CTL / TSB).

## API

- `GET /api/v1/analytics` — текущие метрики сна, нагрузки, восстановления и трендов.
- `GET /api/v1/analytics/training-form?days=90` — дневной ряд
  `{date, daily_load, atl, ctl, tsb}` для графика формы. `days` ограничен
  диапазоном `7…365`; значения округляются до 1 знака.
- `GET /api/v1/stats/activities`, `GET /api/v1/stats/activities/recent`,
  `GET /api/v1/stats/sleep` — статистика активности и сна.

## Тесты

```bash
pytest                          # бэкенд
cd src/garmin_stat/frontend && npm run test:e2e   # фронтенд E2E
```

## Разработка плагина

Плагин — это класс, наследующий `GarminStatPlugin` (API v1), зарегистрированный
через entry point в группе `garmin_stat.plugins`.

```python
from garmin_stat.plugins.base import GarminStatPlugin, PluginContext, PluginEvent

class MyPlugin(GarminStatPlugin):
    name = "my-plugin"
    version = "1.0.0"

    def on_startup(self, context: PluginContext) -> None:
        # context.db — сессия БД (только чтение по соглашению)
        # context.config — namespaced-конфиг из [plugins.my-plugin]
        # context.bus — шина событий
        self.cfg = context.config

    def on_event(self, event: PluginEvent) -> None:
        if event.name == "anomaly_detected":
            ...  # event.payload: metric, value, mean, std, z_score
        elif event.name == "recommendation_generated":
            ...  # event.payload: key, title, description, severity
```

Регистрация в `pyproject.toml` пакета плагина:

```toml
[project.entry-points."garmin_stat.plugins"]
my-plugin = "my_package.plugin:MyPlugin"
```

Ядро обнаруживает плагин при старте, вызывает `on_startup` и подписывает `on_event`
на события `anomaly_detected` и `recommendation_generated`. Сбой одного плагина
изолируется и не влияет на остальные.

Конфиг плагина задаётся в файле `GARMIN_STAT_CONFIG`:

```toml
[plugins.my-plugin]
some_option = "value"
```
