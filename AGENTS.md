# AGENTS.md

The operating contract for every coding agent in this repository. Claude Code also reads `CLAUDE.md`, which holds the step-by-step way of working and the validation rules.

## Project

The API of Loja, an e-commerce that sells through its own site. The server decides price, stock, role, status and who owns each order; the site in `lojita` only shows them. Docs and code are in English. Emails are in Brazilian Portuguese; errors leave the API as codes and the site writes the message. The owner is answered in simple Portuguese.

Stack: Python 3.14 with uv, FastAPI, Pydantic v2, SQLAlchemy 2 with Alembic on Neon Postgres, Redis for the login, Cloudinary for photos, Stripe for payment, Melhor Envio for shipping, Resend for email. Published on Railway next to the site.

**The code is halfway.** The database base, the errors, the accounts and the login are ready (steps 2A and 2B). The catalogue does not exist: the old one was removed and step 3B writes the new one. Two old files wait for it, `helpers/image.py` and `utils/slug.py`, listed in `extend-exclude` in `pyproject.toml`: nothing uses them, so do not extend or copy them. New code follows the ADRs.

## Where things are written down

- `docs/PRD.md`: business rules (BR-NNN), release plan, out of scope and open decisions (D-NN). It applies to both repositories.
- `CONTEXT.md`: the vocabulary of both repositories.
- `docs/adr/`: decisions that are hard to reverse, with the alternatives turned down.
- Screens: `../lojita/docs/PRD.md` and `../lojita/docs/adr/`, in the sibling folder.

If a task contradicts one of them, say so before changing anything. An open decision is not settled in code: ask the owner.

## Commands

| What | Command | Gate | State on 2026-12-24 |
|---|---|---|---|
| Install | `uv sync --locked` | | |
| Run | `uv run uvicorn main:app --reload --loop asyncio:SelectorEventLoop` | | needs the variables of the README, a Redis and the tables in the database |
| Tests | `uv run pytest` | yes | passes, 214 tests; needs `TEST_DATABASE_URL`, and uses an imitation of Redis |
| Lint | `uv run ruff check .` | yes | passes |
| Format | `uv run ruff format --check .` | yes | passes |
| Packages | `uv run pip-audit --ignore-vuln CVE-2026-137940` | yes | passes |
| API for the site's tests | `uv run python -m tests.site_server` | | needs `TEST_DATABASE_URL`, which it erases, and `TEST_EMAILS_FILE`; port 8100, one founder, no email sent |
| First founder | `uv run python -m scripts.create_founder` | | asks for name, email and password; refuses when there is a founder |
| Apply migrations | `uv run alembic upgrade head` | | there is none yet; uses the direct address |
| New migration | `uv run alembic revision --autogenerate --rev-id 0001 -m "what changes"` | | read it and replace the SQL text it writes with expressions |

The first migration is created in step 3A, when the owner has created the Neon project. Do not create one before that. Until then any Postgres 18 works and the tests create the tables from the models. In 3A they go back to `alembic upgrade head`, with a test for the downgrade and one for `alembic check`.

Step 3A also splits the database access in two users and replaces the three address variables (ADR 0002, last amendment). Keep the current ones until then.

The ignored vulnerability is in Pillow's `ImageMath`, which this project does not use, and has no fixed version yet. Remove the exception when there is one. GitHub runs the gates on every pull request and on `main` (`.github/workflows/ci.yml`). There the package check only warns: a new vulnerability does not block a merge.

## Layout

- `routes/`: receives the request, calls a service, returns the response. No business rule and no query.
- `services/`: classes with the business rules. They receive repositories, never the database session.
- `repositories/`: every database query and every Redis command. Each one receives the session of the request with `Depends(Database.session)`, or Redis with `Depends(RedisClient.connection)`. `transaction.py` commits: a service decides when, because emails leave only after it.
- `models/`: the database tables, one file each. A new one is imported in `migrations/env.py` and `tests/conftest.py`, or neither sees it. Importing it is what registers the table, so in `migrations/env.py` the name looks unused; `pyproject.toml` tells ruff to accept that there.
- `schemas/`: the shape of the data that comes in, goes out to the site or is read from the environment (`schemas/env.py`).
- `config/env.py` reads and checks the variables; `config/database.py` has the `Database` class and `config/redis_client.py` the `RedisClient` class. `helpers/error_codes.py`: every code the API answers with.
- `helpers/dependencies.py`: who is signed in, which role they have and whether the CSRF token matches.
- `clients/`: one module for each outside service. `scripts/`: commands run by hand on the server.

## Rules

- JSON in and out is `camelCase` (`categoryId`, `imageUrl`). Inherit from `schemas/base.py`, which converts the names and refuses extra fields, and keep `snake_case` in Python.
- Routes have no trailing slash: with one, FastAPI redirects and a POST coming through the site fails with 503.
- Admin routes identify a product by `id`; the public page uses the slug.
- `services/attempt_limiter.py` counts an attempt in Redis before the work it allows, so a refused or simultaneous request also counts.
- `APP_ENV=development` allows cookies without HTTPS and, with no Resend key, prints emails in the terminal. The default is `production`, so a forgotten variable is the safe one.
- Never keep identity, session or a per-user database client in a global variable: that is how a visitor got another person's identity (ADR 0003).
- Redis holds what expires by itself: sessions, attempts, recovery links and confirmation codes (ADR 0003). It is not a cache here: the only cache is in the site (frontend ADR 0002), because two in a row show old data for longer. The account, the stock and its queue live in Postgres.
- Every key of the API starts with `api:` and has an expiry. A Redis that is down or slow is a 503 and nobody signs in; never read that as "no session" or "no attempt".
- Every moment is in UTC, the same instant in every country: `datetime.now(UTC)` in Python, never `datetime.now()` without it, and `func.now()` for what is saved in a column. The site turns a date into the local time.
- Nothing sent to the browser about the login has the account id: not the tokens, not `/session`.
- On Windows, psycopg in async mode does not run on the default event loop (ADR 0002). That is why the run command has `--loop`.
- Uvicorn writes the whole address of each request in its own log. Personal data and tokens go in the body, never in a path or a query.
- Money is `Decimal`, never `float`. Stripe amounts are whole cents.
- `__init__.py` files stay empty.
- A new environment variable goes in `schemas/env.py` with its type and check, in `.env.example` and in the README. Nothing else reads `os.environ`.

## What must never break

| Rule | Enforced in | Covered by |
|---|---|---|
| BR-001 only signed-in customers buy | step 7; an unconfirmed account already gets no session | not covered yet |
| BR-002 sign-up creates only customers | `schemas/auth.py`, which refuses a role, and the default in `models/account.py` | `tests/test_auth.py`, `tests/test_accounts.py` |
| BR-002 one open account per email | unique index in `models/account.py` | `tests/test_accounts.py` |
| BR-003 password rule | `helpers/passwords.py` | `tests/test_passwords.py` |
| BR-004 sessions never mix, and an ended one opens nothing | `helpers/dependencies.py`, `services/session_service.py`, `repositories/session_repository.py` | `tests/test_sessions.py`, `tests/test_tokens.py` |
| BR-004 limits | `services/attempt_limiter.py` | `tests/test_limits.py` |
| BR-004 a recovery link works once | `services/password_recovery_service.py` | `tests/test_password_recovery.py` |
| BR-006 who manages the store | `helpers/dependencies.py`; only the accounts so far | `tests/test_admin.py` |
| BR-006 a new role ends every open session | `services/account_service.py` | `tests/test_admin.py` |
| BR-026 nobody holds the email of another person | `services/auth_service.py`, where a new sign-up replaces an unconfirmed account | `tests/test_email_verification.py` |
| BR-026 only a confirmed account signs in | `services/auth_service.py`, `repositories/account_repository.py` | `tests/test_email_verification.py` |
| BR-007 the last active founder stays | `services/account_service.py` | `tests/test_admin.py` |
| BR-012 total computed on the server | step 7 | not covered yet |
| BR-016 the last unit sells once | step 7, with a row lock | not covered yet |
| BR-017 only a signed webhook marks an order as paid | step 7 | not covered yet |
| BR-019 customers see only their own orders | step 7, answering 404 | not covered yet |
| BR-024 a full CPF is seen only by its owner and admins | step 7 | not covered yet |
| BR-022 orders are never deleted | step 7, with no route or cascade that deletes one | not covered yet |

## What the checks don't prove

- There is no migration yet, so nothing proves that one creates what the models describe. Even with `alembic check`, a changed `CHECK` is not seen: compare those by eye.
- The tests never wait for a database that went to sleep and never use the pooled address. Both are checked by hand on Neon in step 3A.
- The tests use an imitation of Redis (`fakeredis`). Its timeouts, a restart and a full memory were never tried on a real one. Saving to disk is a setting of the server that no test sees: it is checked by hand in step 3A (ADR 0003).
- Nothing has been tested against a real Neon, Stripe, Melhor Envio, Resend or Cloudinary account. No email has been delivered yet.
- The limits per address trust the `X-Real-IP` the site passes on. That Railway writes it and discards the visitor's own is only in its documentation.
- The Railway deploy has never been tested.

## Done when

- Every gate command passed and its output was shown.
- A route that needs a role was tried signed out, as a customer and with the right role.
- The PRD, `CONTEXT.md` or an ADR changed in the same change when a rule, a term or a decision changed, and the step status in the PRD is current.
