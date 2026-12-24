# Architecture Decision Records

An ADR records one decision that a reader of the code would otherwise question or undo: what was observed, what was chosen, what was turned down and what it costs. Requirements live in [docs/PRD.md](../PRD.md) and working rules in [AGENTS.md](../../AGENTS.md). Decisions that only touch the screens are in the [frontend repository](https://github.com/HebertyRichards/lojita/tree/main/docs/adr).

An ADR here is a decision already taken. Whether it is built yet is in the release plan of the PRD.

## When to write one

Only when all three hold:

1. **Contested or surprising.** A reasonable person would try the other thing.
2. **Expensive or quiet to get wrong.** Undoing it costs a migration, a rewrite, money or customer data, or nobody would notice the mistake.
3. **Settled.** If it is still being argued, it is an open decision (D-NN) in the PRD.

A conventional choice with no rejected alternative is a rule in AGENTS.md. A product behaviour is a requirement in the PRD.

## Shape

Context, Decision, Alternatives (optional), Rejected alternatives (at least one) and Consequences, in that order. The file starts at the title, with no metadata block above it.

## Amendments, not new ADRs

A revisited decision gets `## Amendment (<reason>)` at the end of the same ADR. The original text is not edited and numbers are never reused.

## Index

| ADR | Decision |
| --- | --- |
| [0001](0001-site-and-api-on-railway-with-a-private-api.md) | Site and API on Railway, with the API off the internet |
| [0002](0002-postgres-on-neon.md) | Postgres on Neon, with SQLAlchemy and Alembic. Amended: the stock queue also lives here, not in Redis, which the API uses only for the login; how to connect, in which region and where the tests run; one database user for the API and another for migrations, in step 3A |
| [0003](0003-own-login-with-sessions-in-the-database.md) | Own login, with sessions in the database. Amended: 1-hour JWT renewed by a single-use refresh token; sessions, attempts and codes in Redis, and only confirmed accounts sign in; a login ends after 30 days without use, or 7 for whoever manages the store, and a new role ends every session; that Redis saves to disk |
| [0004](0004-photos-on-cloudinary.md) | Photos on Cloudinary, uploaded by the API |
| [0005](0005-stripe-hosted-payment-confirmed-by-webhook.md) | Stripe-hosted payment, confirmed only by the webhook. Amended: the checkout is a page of our own site |
| [0006](0006-email-through-resend.md) | Email through Resend, over HTTPS. Amended: without a domain, only the owner can create an account |
| [0007](0007-shipping-through-melhor-envio.md) | Shipping through Melhor Envio, in the test environment until the store opens |
