FROM python:3.13-slim AS base
RUN pip install --no-cache-dir uv==0.14.0
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN useradd --create-home app

FROM base AS development
RUN uv sync --frozen --no-cache
COPY . .
USER app

FROM base AS production
RUN uv sync --frozen --no-cache --no-dev
COPY alembic.ini ./
COPY alembic alembic
COPY app app
USER app
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
