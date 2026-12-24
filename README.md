# Loja: backend

REST API of an e-commerce, built with FastAPI. The site is in [lojita](https://github.com/HebertyRichards/lojita).

> **Work in progress.** This README describes the target stack. The login, catalogue and photo code still uses the previous provider, which steps 2B and 3B of the [release plan](docs/PRD.md) replace. Until then the API starts and `/health` works, but the endpoints under `/api` answer 500.

- [Business rules and release plan](docs/PRD.md)
- [Technical decisions](docs/adr/README.md)
- [Vocabulary](CONTEXT.md)
- [Rules for working on the code](AGENTS.md)

## Tech stack

| | |
|---|---|
| Framework | FastAPI (ASGI) |
| Language | Python 3.14, with [uv](https://docs.astral.sh/uv/) for the packages |
| Validation | Pydantic v2 |
| Database | Neon Postgres, with SQLAlchemy 2 and Alembic |
| Login | Own accounts, with a 1-hour JWT and a single-use refresh token, both in HttpOnly cookies |
| Photos | Cloudinary, after Pillow reduces them to WebP |
| Payment | Stripe, with our own checkout page in the site and the webhook processed here |
| Shipping | Melhor Envio: quote, label and tracking |
| Email | Resend, over HTTPS |
| Hosting | Railway, on the private network |

## Setup

Until step 3A, use any Postgres 18 with two empty databases, one for the API and one for the tests. In step 3A the database moves to [Neon](https://neon.com). Then:

```bash
uv sync --locked
cp .env.example .env           # and fill in the three addresses
uv run alembic upgrade head    # creates the tables, once the first migration exists
uv run uvicorn main:app --reload --loop asyncio:SelectorEventLoop
```

`--loop` is needed on Windows, where the database driver refuses the default event loop. It does no harm elsewhere.

The API runs at [http://localhost:8000](http://localhost:8000), with interactive docs at [http://localhost:8000/docs](http://localhost:8000/docs).

## Environment variables

The API checks them when it starts, with the rules in `schemas/env.py`. If one is missing or wrong, it stops and says which one and why, without showing the value.

| Variable | Required | From step | Description |
|---|---|---|---|
| `DATABASE_URL` | yes | until 3A | Address used by the application |
| `DATABASE_URL_DIRECT` | yes | until 3A | Address used only by migrations, without a connection pool |
| `TEST_DATABASE_URL` | for tests | until 3A | Address of the test database. The tests erase every table in it, and refuse to run if it is the same database as the other two |
| `DATABASE_HOST` | yes | 3A | Neon host with `-pooler`. Migrations use the same one without it |
| `DATABASE_NAME` | yes | 3A | Database name |
| `DATABASE_USER`, `DATABASE_PASSWORD` | yes | 3A | User of the API, which only reads and writes rows |
| `MIGRATION_USER`, `MIGRATION_PASSWORD` | for migrations and tests | 3A | Owner of the tables. Never set on the API's service in Railway |
| `TEST_DATABASE_HOST` | for tests | 3A | Host of the `tests` branch, which has the same users |
| `DATABASE_SSLMODE` | no | 3A | `require` when absent; `disable` only for a database on the same machine |
| `FRONTEND_URL` | yes | 2B | Public address of the site, used in email links |
| `CORS_ORIGINS` | no | until 2B | JSON list, such as `["http://localhost:3000"]` |
| `JWT_SECRET` | yes | 2B | Signs the access token. Random, at least 32 bytes, different in each environment |
| `RESEND_API_KEY` | yes | 2B | Resend key |
| `EMAIL_FROM` | yes | 2B | Sender address |
| `CLOUDINARY_URL` | yes | 3B | Cloudinary address with its credentials |
| `STRIPE_SECRET_KEY` | yes | 7 | Stripe key; a test key until the store opens |
| `STRIPE_PUBLISHABLE_KEY` | yes | 7 | Stripe's public key, handed to the checkout page. From the same account and mode as the secret one |
| `STRIPE_WEBHOOK_SECRET` | yes | 7 | Verifies the Stripe notifications |
| `MELHOR_ENVIO_CLIENT_ID` | yes | 7 | Our application in Melhor Envio; the test one until the store opens |
| `MELHOR_ENVIO_CLIENT_SECRET` | yes | 7 | Its secret |
| `MELHOR_ENVIO_TOKEN_KEY` | yes | 7 | Encrypts, in the database, the access Melhor Envio gives us. Random, different in each environment |
| `REDIS_URL` | no | until 2B | The old cache. In step 2B it leaves the API; the site has its own |

## Tests

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

## Existing endpoints

Cart, orders, payment, offers and banners do not exist yet. `STAFF` means admin or founder.

`GET /health` is public and answers 200 when the API reaches the database, and 503 when it does not.

### Auth: `/api/auth`

| Method | Path | Access | Description |
|---|---|---|---|
| POST | `/register` | public | Creates a customer account |
| POST | `/login` | public | Signs in |
| POST | `/logout` | signed in | Signs out |
| GET | `/session` | signed in | Data of the signed-in person |
| POST | `/recover-password` | public | Sends the recovery link |
| POST | `/reset-password` | recovery link | Sets a new password |
| PUT | `/change-password` | signed in | Changes the password |

### Categories: `/api/categories`

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/` | public | Lists the categories |
| GET | `/{slug}` | public | One category |
| POST | `/` | STAFF | Creates |
| PUT | `/{slug}` | STAFF | Updates |
| DELETE | `/{slug}` | STAFF | Deletes |

### Products: `/api/products`

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/` | public | Paginated list (`search`, `category_id`, `page`, `limit`) |
| GET | `/{slug}` | public | One product |
| POST | `/` | STAFF | Creates |
| PUT | `/{slug}` | STAFF | Updates |
| POST | `/{slug}/image` | STAFF | Uploads the photo |
| DELETE | `/{slug}` | STAFF | Deletes |

### Admin: `/api/admin`

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/users` | STAFF | Lists the accounts |
| PATCH | `/users/{id}/role` | FOUNDER | Changes a role |
| DELETE | `/users/{id}` | FOUNDER | Deletes an account |

## Deploy

Railway, in the same project as the site and without a public domain ([ADR 0001](docs/adr/0001-site-and-api-on-railway-with-a-private-api.md)). The deploy has not been tested yet.

```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```
