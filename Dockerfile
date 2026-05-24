# --- Этап 1: сборка фронтенда (Vite/React) ---
FROM node:20-alpine AS frontend
WORKDIR /fe
COPY src/garmin_stat/frontend/package.json src/garmin_stat/frontend/package-lock.json ./
RUN npm ci
COPY src/garmin_stat/frontend/ ./
RUN npm run build

# --- Этап 2: Python runtime ---
FROM python:3.12-slim AS runtime
WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=180 \
    PIP_RETRIES=5

# Исходники пакета и метаданные сборки
COPY pyproject.toml README.md ./
COPY src/ ./src/
COPY alembic.ini ./
COPY alembic/ ./alembic/

# Скомпилированный фронтенд кладём туда, откуда FastAPI отдаёт статику
COPY --from=frontend /fe/dist ./src/garmin_stat/frontend/dist

# Editable-установка: пакет остаётся в /app/src, чтобы путь до frontend/dist совпадал
RUN pip install -e .

EXPOSE 8000

# По умолчанию — веб-сервер + планировщик. Схема БД создаётся при старте (create_all).
CMD ["garmin-stat", "serve", "--host", "0.0.0.0", "--port", "8000"]
