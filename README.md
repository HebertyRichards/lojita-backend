# Loja — Backend

E-commerce REST API built with FastAPI, SQLAlchemy 2 async, and Neon PostgreSQL.

## Tech Stack

| | |
|---|---|
| Framework | FastAPI (ASGI) |
| Language | Python 3.12 |
| Validation | Pydantic v2 |
| ORM | SQLAlchemy 2 async + asyncpg |
| Database | Neon PostgreSQL (serverless) |
| Migrations | Alembic (async mode) |
| Cache | Redis — optional via `REDIS_ENABLED` |
| Auth | JWT (python-jose) + httpOnly cookies |
| Password | passlib[bcrypt] |
| Email | aiosmtplib (async SMTP) |

## Prerequisites

- Python 3.12+
- A Neon PostgreSQL database (or any PostgreSQL with `asyncpg`)
- Redis (optional)

## Getting Started

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env — set DATABASE_URL and SECRET_KEY at minimum

# Run migrations
alembic upgrade head

# Start development server
uvicorn main:app --reload
```

API available at [http://localhost:8000](http://localhost:8000).  
Interactive docs at [http://localhost:8000/docs](http://localhost:8000/docs).

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | yes | `postgresql+asyncpg://user:pass@host/db?sslmode=require` |
| `SECRET_KEY` | yes | Random 256-bit hex string for JWT signing |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | no | Default: `30` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | no | Default: `7` |
| `REDIS_URL` | no | `redis://localhost:6379` |
| `REDIS_ENABLED` | no | `false` — toggle Redis cache |
| `REDIS_TTL_SECONDS` | no | Default: `3600` |
| `SMTP_HOST` | no | e.g. `smtp.gmail.com` |
| `SMTP_PORT` | no | Default: `587` |
| `SMTP_USER` | no | Sender email address |
| `SMTP_PASSWORD` | no | SMTP password / app password |
| `FRONTEND_URL` | no | Default: `http://localhost:3000` |
| `CORS_ORIGINS` | no | JSON array, default: `["http://localhost:3000"]` |

## Project Structure

```
projetinho-backend/
├── main.py           # FastAPI app, middleware registration, router inclusion
├── config.py         # Pydantic BaseSettings — reads from .env
├── dependencies.py   # FastAPI DI: services, session, auth guards
├── middleware.py     # FIFOQueueMiddleware — CPU/memory overflow protection
├── cache.py          # RedisCache with 3-attempt retry + graceful degradation
├── models/           # SQLAlchemy ORM models
├── schemas/          # Pydantic request/response schemas
├── repositories/     # Database access layer (Repository pattern)
├── services/         # Business logic (class-based, instance methods)
├── routes/           # FastAPI routers — orchestrate only, no business logic
├── utils/            # security, slug, email helpers
├── database/
│   └── session.py    # Async engine + session factory
└── alembic/          # Migration scripts
```

## API Endpoints

### Auth — `/api/auth`

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/register` | — | Create account |
| POST | `/login` | — | Login → access + refresh token |
| POST | `/logout` | Bearer | Invalidate refresh token |
| POST | `/refresh` | — | Issue new access token via refresh cookie |
| POST | `/recover-password` | — | Send password reset email |
| POST | `/reset-password` | — | Reset password via token |
| GET | `/me` | Bearer | Authenticated user data |

### Products — `/api/products`

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/` | — | Paginated list with search and category filter |
| GET | `/featured` | — | Up to 6 featured products |
| GET | `/{slug}` | — | Product detail by slug |
| POST | `/` | ADMIN | Create product |
| PUT | `/{id}` | ADMIN | Update product |
| DELETE | `/{id}` | ADMIN | Delete product |

### Categories — `/api/categories`

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/` | — | List all categories |
| POST | `/` | ADMIN | Create category |
| DELETE | `/{id}` | ADMIN | Delete category |

## Architecture

**Request flow:**

```
HTTP Request
  └── FIFOQueueMiddleware (max 10 concurrent / max 100 queued)
        └── CORSMiddleware
              └── Router
                    └── DI: session + cache + service injected
                          └── Service (business logic)
                                ├── Redis cache (miss → DB)
                                └── Repository → SQLAlchemy → PostgreSQL
```

**Repository pattern** — services call `repo.get_by_slug(slug)`, never raw ORM. Decouples business logic from the database layer.

**FIFO Queue** — `asyncio.Semaphore(10)` limits concurrent processing. Requests beyond 100 queued receive 503 immediately instead of accumulating in memory.

**Redis retry** — every Redis operation retries 3 times sequentially. On total failure returns `None` (graceful degradation to DB) — cache is best-effort and never blocks the main flow.

## Migrations

```bash
# Generate migration after model changes
alembic revision --autogenerate -m "description"

# Apply all pending migrations
alembic upgrade head

# Rollback last migration
alembic downgrade -1
```

## Deploy

Target: **Railway**

```bash
# Start command
uvicorn main:app --host 0.0.0.0 --port $PORT
```

Set all environment variables in the Railway dashboard. `DATABASE_URL` should be the Neon connection string.

For full architecture and implementation details see [especificacoes.md](./especificacoes.md).
