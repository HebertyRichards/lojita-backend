# AGENTS.md

The operating contract for every coding agent in this repository. Claude Code also reads `CLAUDE.md`, which holds the step-by-step way of working and the validation rules.

## Project

The API of Loja, an e-commerce that sells through its own site. The server decides price, stock, role, status and who owns each order; the site in `lojita` only shows them. Docs and code are in English. Messages the customer reads are in Brazilian Portuguese, and the owner is answered in simple Portuguese.

Stack: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 with Alembic on Neon Postgres, Cloudinary for photos, Stripe for payment, Resend for email. Published on Railway next to the site.

**The code is not there yet.** Database, login and photo code still use the previous provider and are replaced in steps 2 and 3 of the PRD. Do not extend or patch that old code outside those steps; new code follows the ADRs.

## Where things are written down

- `docs/PRD.md`: business rules (BR-NNN), release plan, out of scope and open decisions (D-NN). It applies to both repositories.
- `CONTEXT.md`: the vocabulary of both repositories.
- `docs/adr/`: decisions that are hard to reverse, with the alternatives turned down.
- Screens: `../lojita/docs/PRD.md` and `../lojita/docs/adr/`, in the sibling folder.

If a task contradicts one of them, say so before changing anything. An open decision is not settled in code: ask the owner.

## Commands

| What | Command | Gate | State on 2026-12-23 |
|---|---|---|---|
| Create the environment | `python -m venv .venv` | | |
| Install | `pip install -r requirements.txt` | | |
| Run | `uvicorn main:app --reload` | | needs the variables in the README |
| Syntax check | `python -m compileall -q config helpers routes schemas services utils main.py` | yes | passes |

There are no tests, linter or migrations yet, and `requirements.txt` pins no versions. Step 2 adds all four and updates this table.

## Layout

- `routes/`: receives the request, calls a service, returns the response. No business rule and no query.
- `services/`: classes with the business rules.
- `repositories/` (step 2): every database query.
- `models/` (step 2): SQLAlchemy tables. `schemas/`: Pydantic input and output.
- `helpers/dependencies.py`: who is signed in and which role they have.

## Rules

- JSON in and out is `camelCase` (`categoryId`, `imageUrl`). Today the input expects `category_id` while the site sends `categoryId`, so creating a product fails with 422. Fix it with a Pydantic alias and keep `snake_case` in Python.
- Routes have no trailing slash: with one, FastAPI redirects and a POST coming through the site fails with 503.
- Admin routes identify a product by `id`; the public page uses the slug. Today the API edits by slug while the site sends the `id`.
- Never keep identity, session or a per-user database client in a global variable: that is how a visitor got another person's identity (ADR 0003).
- Redis is optional and caches only public product and category lists. Role, session, price and stock always come from the database.
- Money is `Decimal`. The current code converts it to `float`: do not copy that. Stripe amounts are whole cents.

## What must never break

| Rule | Enforced in | Covered by |
|---|---|---|
| BR-001 only signed-in customers buy | step 7 | not covered yet |
| BR-002 sign-up creates only customers | `services/auth_service.py`, rewritten in step 2 | not covered yet |
| BR-004 sessions never mix | **broken today** in the shared client under `config/`, fixed in step 2 | not covered yet |
| BR-006 who manages the store | `helpers/dependencies.py` | not covered yet |
| BR-012 total computed on the server | step 7 | not covered yet |
| BR-016 the last unit sells once | step 7, with a row lock | not covered yet |
| BR-017 only a signed webhook marks an order as paid | step 7 | not covered yet |
| BR-019 customers see only their own orders | step 7, answering 404 | not covered yet |

## What the checks don't prove

- `compileall` only finds syntax errors. Nothing proves today that a route works.
- Nothing has been tested against a real Neon, Stripe, Resend or Cloudinary account.
- The Railway deploy has never been tested.

## Done when

- Every gate command passed and its output was shown.
- A route that needs a role was tried signed out, as a customer and with the right role.
- The PRD, `CONTEXT.md` or an ADR changed in the same change when a rule, a term or a decision changed, and the step status in the PRD is current.
