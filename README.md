# Loja: backend

REST API of an e-commerce, built with FastAPI. The site is in [lojita](https://github.com/HebertyRichards/lojita).

> **Work in progress.** This README describes the target stack. Accounts and login work. Products, photos, orders and payment come in the next steps of the [release plan](docs/PRD.md).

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
| Login | Own accounts confirmed by email, with a 1-hour JWT and a single-use refresh token, both in HttpOnly cookies |
| Sessions, attempts and codes | Redis, each with its expiry |
| Photos | Cloudinary, after Pillow reduces them to WebP |
| Payment | Stripe, with our own checkout page in the site and the webhook processed here |
| Shipping | Melhor Envio: quote, label and tracking |
| Email | Resend, over HTTPS |
| Hosting | Railway, on the private network |

## Setup

Until step 3A, use any Postgres 18 with two empty databases, one for the API and one for the tests. In step 3A the database moves to [Neon](https://neon.com). A Redis is needed too, version 7.2 or newer; the tests do without it. Then:

```bash
uv sync --locked
cp .env.example .env                      # and fill in the variables below
uv run alembic upgrade head               # creates the tables, once the first migration exists
uv run python -m scripts.create_founder   # the first founder; asks for name, email and password
uv run uvicorn main:app --reload --loop asyncio:SelectorEventLoop
```

On your machine, set `APP_ENV=development`. The login cookies then work without HTTPS and, with no `RESEND_API_KEY`, emails appear in the terminal instead of being sent.

`--loop` is needed on Windows, where the database driver refuses the default event loop. It does no harm elsewhere.

The API runs at [http://localhost:8000](http://localhost:8000), with interactive docs at [http://localhost:8000/docs](http://localhost:8000/docs) when `APP_ENV` is `development`.

## Environment variables

The API checks them when it starts, with the rules in `schemas/env.py`. If one is missing or wrong, it stops and says which one and why, without showing the value.

| Variable | Required | From step | Description |
|---|---|---|---|
| `DATABASE_URL` | yes | until 3A | Address used by the application |
| `DATABASE_URL_DIRECT` | yes | until 3A | Address used only by migrations, without a connection pool |
| `TEST_DATABASE_URL` | for tests | until 3A | Address of the test database. The tests erase every table in it, and refuse to run if it is the same database as the other two |
| `TEST_REDIS_URL` | no | 2C | Only for `tests.site_server`: its Redis, where it erases the keys starting with `api:`. Never the address in `REDIS_URL`. Without it, an imitation starts |
| `TEST_EMAILS_FILE` | for `tests.site_server` | 2C | File that receives the emails, one JSON per line. Emptied at each start |
| `REDIS_URL` | yes | 2B | Address of the Redis that holds sessions, attempts and codes: `redis://` or `rediss://`. Without it answering, nobody signs in. The published one must save to disk (ADR 0003) |
| `DATABASE_HOST` | yes | 3A | Neon host with `-pooler`. Migrations use the same one without it |
| `DATABASE_NAME` | yes | 3A | Database name |
| `DATABASE_USER`, `DATABASE_PASSWORD` | yes | 3A | User of the API, which only reads and writes rows |
| `MIGRATION_USER`, `MIGRATION_PASSWORD` | for migrations and tests | 3A | Owner of the tables. Never set on the API's service in Railway |
| `TEST_DATABASE_HOST` | for tests | 3A | Host of the `tests` branch, which has the same users |
| `DATABASE_SSLMODE` | no | 3A | `require` when absent; `disable` only for a database on the same machine |
| `APP_ENV` | no | 2B | `production` when absent. `development` only on your own machine |
| `FRONTEND_URL` | yes | 2B | Public address of the site, used in email links. `https://`, except in development |
| `JWT_SECRET` | yes | 2B | Signs the login tokens. Random, at least 32 bytes, different in each environment. Changing it signs everyone out |
| `RESEND_API_KEY` | yes, except in development | 2B | Resend key |
| `EMAIL_FROM` | yes | 2B | Sender, such as `Loja <name@domain.com>` |
| `CLOUDINARY_URL` | yes | 3B | Cloudinary address with its credentials |
| `STRIPE_SECRET_KEY` | yes | 7 | Stripe key; a test key until the store opens |
| `STRIPE_PUBLISHABLE_KEY` | yes | 7 | Stripe's public key, handed to the checkout page. From the same account and mode as the secret one |
| `STRIPE_WEBHOOK_SECRET` | yes | 7 | Verifies the Stripe notifications |
| `MELHOR_ENVIO_CLIENT_ID` | yes | 7 | Our application in Melhor Envio; the test one until the store opens |
| `MELHOR_ENVIO_CLIENT_SECRET` | yes | 7 | Its secret |
| `MELHOR_ENVIO_TOKEN_KEY` | yes | 7 | Encrypts, in the database, the access Melhor Envio gives us. Random, different in each environment |

## Tests

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

GitHub runs these on every pull request and on `main`, plus `pip-audit`, which only warns.

The browser tests of the site use the real API, started with:

```bash
uv run python -m tests.site_server
```

It listens on port 8100, erases the test database, creates one founder and writes the emails to `TEST_EMAILS_FILE` instead of sending them. Of `.env` it reads only the test variables, and the two addresses it refuses to erase.

## Existing endpoints

Products, cart, orders, payment, offers and banners do not exist yet. Every request that changes something for a signed-in person needs the header `X-CSRF-Token`, with the value received at sign-in or from `/session`.

`GET /health` is public and answers 200 when the API reaches the database and Redis, and 503 when it does not.

### Auth: `/api/auth`

| Method | Path | Access | Description |
|---|---|---|---|
| POST | `/register` | public | Creates a customer account and sends the confirmation code. Does not sign in |
| POST | `/verify-email` | public | Confirms the account with email, password and code, and signs in |
| POST | `/resend-verification` | public | Sends another code, with the same answer for an unknown email |
| POST | `/login` | public | Signs in. An account not confirmed yet gets `EMAIL_NOT_VERIFIED` |
| POST | `/refresh` | refresh cookie | Replaces the login cookies |
| POST | `/logout` | signed in | Signs out |
| GET | `/session` | signed in | Data of the signed-in person and the CSRF token |
| POST | `/recover-password` | public | Sends the recovery link, with the same answer for an unknown email |
| POST | `/reset-password` | recovery link | Sets a new password, and confirms the email |
| PUT | `/change-password` | signed in | Changes the password |

### Accounts: `/api/admin/users`

| Method | Path | Access | Description |
|---|---|---|---|
| GET | (none) | FOUNDER | Lists the accounts (`page`, `limit`) |
| PATCH | `/{id}/role` | FOUNDER | Changes a role |
| PATCH | `/{id}/active` | FOUNDER | Enables or disables an account |

## Deploy

Railway, in the same project as the site and without a public domain ([ADR 0001](docs/adr/0001-site-and-api-on-railway-with-a-private-api.md)). The deploy has not been tested yet.

```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```
