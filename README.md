# Sened

## Local development

```bash
cp .env.example .env
uv sync
docker compose up -d
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
uv run celery -A app.core.celery_app.celery_app worker -Q ingest -l info
```

Copy `.env.example` to `.env` before starting and configure your secrets and API keys. Compose brings up Postgres (`pgvector`), MinIO, and Redis; run the API and Celery worker on the host in separate terminals.