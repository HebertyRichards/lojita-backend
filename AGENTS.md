# AGENTS.md

The operating contract for every coding agent in this repository. Claude Code also reads `CLAUDE.md`, which holds the step-by-step way of working and the validation rules.

## Project

The API of Loja, an e-commerce that sells through its own site. The server decides price, stock, role, status and who owns each order; the site in `lojita` only shows them. Docs and code are in English. Emails are in Brazilian Portuguese; errors leave the API as codes and the site writes the message. The owner is answered in simple Portuguese.

Stack: Python 3.14 with uv, FastAPI, Pydantic v2, SQLAlchemy 2 with Alembic on Neon Postgres, Cloudinary for photos, Stripe for payment, Melhor Envio for shipping, Resend for email. Published on Railway next to the site.

**The code is halfway.** The database base, the errors and the tests are new (step 2A). Login, catalogue and photo code still use the previous provider, answer 500 without it, and are replaced in steps 2B and 3B of the PRD. Those old files are the ones listed in `extend-exclude` in `pyproject.toml`: do not extend, patch or copy them. New code follows the ADRs.

## Where things are written down

- `docs/PRD.md`: business rules (BR-NNN), release plan, out of scope and open decisions (D-NN). It applies to both repositories.
- `CONTEXT.md`: the vocabulary of both repositories.
- `docs/adr/`: decisions that are hard to reverse, with the alternatives turned down.
- Screens: `../lojita/docs/PRD.md` and `../lojita/docs/adr/`, in the sibling folder.

If a task contradicts one of them, say so before changing anything. An open decision is not settled in code: ask the owner.

## Commands

| What | Command | Gate | State on 2026-12-23 |
|---|---|---|---|
| Install | `uv sync --locked` | | |
| Run | `uv run uvicorn main:app --reload --loop asyncio:SelectorEventLoop` | | needs `DATABASE_URL` and `DATABASE_URL_DIRECT` |
| Tests | `uv run pytest` | yes | passes, 31 tests; needs `TEST_DATABASE_URL` |
| Lint | `uv run ruff check .` | yes | passes |
| Format | `uv run ruff format --check .` | yes | passes |
| Packages | `uv run pip-audit --ignore-vuln CVE-2026-137940` | yes | passes |
| Apply migrations | `uv run alembic upgrade head` | | there is none yet; uses the direct address |
| New migration | `uv run alembic revision --autogenerate --rev-id 0001 -m "what changes"` | | read it and replace the SQL text it writes with expressions |

The first migration is created in step 3A, when the owner has created the Neon project. Do not create one before that. Until then any Postgres 18 works and the tests create the tables from the models. In 3A they go back to `alembic upgrade head`, with a test for the downgrade and one for `alembic check`.

Step 3A also splits the database access in two users and replaces the three address variables (ADR 0002, last amendment). Keep the current ones until then.

The ignored vulnerability is in Pillow's `ImageMath`, which this project does not use, and has no fixed version yet. Remove the exception when there is one. Step 2C makes GitHub run the gates on every push and pull request.

## Layout

- `routes/`: receives the request, calls a service, returns the response. No business rule and no query.
- `services/`: classes with the business rules. They receive repositories, never the database session.
- `repositories/`: every database query. Each one receives the session of the request with `Depends(Database.session)`.
- `models/`: the database tables, one file each. A new one is imported in `migrations/env.py` and `tests/conftest.py`, or neither sees it.
- `schemas/`: the shape of the data that comes in, goes out to the site or is read from the environment (`schemas/env.py`).
- `config/env.py` reads and checks the variables; `config/database.py` has the `Database` class. `helpers/error_codes.py`: every code the API answers with.
- `helpers/dependencies.py`: who is signed in and which role they have.

## Rules

- JSON in and out is `camelCase` (`categoryId`, `imageUrl`). Today the input expects `category_id` while the site sends `categoryId`, so creating a product fails with 422. Fix it with a Pydantic alias and keep `snake_case` in Python.
- Routes have no trailing slash: with one, FastAPI redirects and a POST coming through the site fails with 503.
- Admin routes identify a product by `id`; the public page uses the slug. Today the API edits by slug while the site sends the `id`.
- The password code has a 7-day wait between changes. Do not carry it over in step 2B: BR-004 has limits per hour instead.
- Never keep identity, session or a per-user database client in a global variable: that is how a visitor got another person's identity (ADR 0003).
- The API does not use Redis. The only cache is in the site (frontend ADR 0002), because two caches in a row show old data for longer. The cache the code has today leaves in step 2B. Attempt counters and the stock queue live in Postgres.
- On Windows, psycopg in async mode does not run on the default event loop (ADR 0002). That is why the run command has `--loop`.
- Uvicorn writes the whole address of each request in its own log. Personal data and tokens go in the body, never in a path or a query.
- Money is `Decimal`. The current code converts it to `float`: do not copy that. Stripe amounts are whole cents.
- `__init__.py` files stay empty.
- A new environment variable goes in `schemas/env.py` with its type and check, in `.env.example` and in the README. Nothing else reads `os.environ`.

## What must never break

| Rule | Enforced in | Covered by |
|---|---|---|
| BR-001 only signed-in customers buy | step 7 | not covered yet |
| BR-002 sign-up creates only customers | the default role in `models/account.py`; the sign-up itself in step 2B | `tests/test_accounts.py`, only the default |
| BR-002 one open account per email | unique index in `models/account.py` | `tests/test_accounts.py` |
| BR-004 sessions never mix | **broken today** in the shared client under `config/`, fixed in step 2B | not covered yet |
| BR-006 who manages the store | `helpers/dependencies.py` | not covered yet |
| BR-012 total computed on the server | step 7 | not covered yet |
| BR-016 the last unit sells once | step 7, with a row lock | not covered yet |
| BR-017 only a signed webhook marks an order as paid | step 7 | not covered yet |
| BR-019 customers see only their own orders | step 7, answering 404 | not covered yet |
| BR-024 a full CPF is seen only by its owner and admins | step 7 | not covered yet |
| BR-022 orders are never deleted | step 7, with no route or cascade that deletes one | not covered yet |

## What the checks don't prove

- The old routes have no tests, and lint skips them.
- There is no migration yet, so nothing proves that one creates what the models describe. Even with `alembic check`, a changed `CHECK` is not seen: compare those by eye.
- The tests never wait for a database that went to sleep and never use the pooled address. Both are checked by hand on Neon in step 3A.
- Nothing has been tested against a real Neon, Stripe, Melhor Envio, Resend or Cloudinary account.
- The Railway deploy has never been tested.

## Done when

- Every gate command passed and its output was shown.
- A route that needs a role was tried signed out, as a customer and with the right role.
- The PRD, `CONTEXT.md` or an ADR changed in the same change when a rule, a term or a decision changed, and the step status in the PRD is current.
