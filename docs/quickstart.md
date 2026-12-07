# Quickstart

## Prerequisites

- Docker with Compose v2
- 4 GB RAM minimum for BGE-M3; 8 GB recommended
- A DashScope API key compatible with the configured Qwen region

## 1. Configure

```bash
cp .env.example .env
```

Set `DASHSCOPE_API_KEY`, `API_SECRET_KEY`, and the matching `QWEN_BASE_URL`. Never commit `.env`.

## 2. Start

```bash
docker compose up --build
```

The backend runs Alembic before starting uvicorn. The worker shares the uploads volume and Hugging Face cache.

## 3. Create an account and organization

Open http://localhost:8000/docs, then:

1. `POST /api/v1/auth/register`
2. `POST /api/v1/auth/login` using form fields `username` and `password`
3. `POST /api/v1/auth/organizations`

Send the bearer token in `Authorization`. If you belong to multiple organizations, send `X-Organization-ID`.

## 4. Upload and ask

1. `POST /api/v1/documents/` with multipart `file` and optional `visibility`.
2. Poll `GET /api/v1/documents/{id}` until `status` is `ready`.
3. `POST /api/v1/chat/` with `{"query": "Your question"}`.
4. Inspect `citations` in the response, or use `POST /api/v1/chat/stream`.

## Native tests

```bash
cd backend
pip install --index-url https://pypi.org/simple \
  --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.lock
export DATABASE_URL=postgresql+asyncpg://raguser:ragpassword@localhost:5432/ragdb
alembic upgrade head
pytest
```

The database must already have the `vector` extension available.
