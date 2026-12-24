# ADR 0006: Email through Resend, over HTTPS

## Context

The store sends password recovery and order emails (BR-005, BR-020). The Railway Hobby plan [blocks SMTP](https://docs.railway.com/reference/outbound-networking), so Gmail over SMTP, from the old specification, does not work. The owner wants no provider stamp in the emails and has no domain yet.

Without a verified domain, Resend [delivers only to the account owner's email](https://resend.com/docs/knowledge-base/403-error-resend-dev-domain). The domain must be our own: [a shared or public one does not qualify](https://resend.com/docs/dashboard/domains/introduction).

## Decision

- Send through the Resend API with its official Python library in async mode.
- Put every send behind one interface in the API. No service knows about Resend directly.
- Store the order email in a table, in the same transaction that changes the status, and send it afterwards with retries.
- Give each message its own [`Idempotency-Key`](https://resend.com/docs/dashboard/emails/idempotency-keys), so a retry does not duplicate it.
- Until there is a domain, the store is a demo (BR-023) and tests use the owner's own account.

## Rejected alternatives

- **Brevo.** It writes to any customer without a domain and gives 300 emails per day. Refused by the owner because of the "Sent with Brevo" stamp on the free plan. It also replaces the sender with an address of its own that customers do not recognise.
- **Gmail over SMTP.** Free and needs no domain. Blocked on the Hobby plan.

## Consequences

- Without a domain, anyone else who signs up on the demo gets no email and cannot recover a password. The screen must say so.
- The [free plan](https://resend.com/docs/knowledge-base/account-quotas-and-limits) gives 100 emails per day and 3,000 per month. Above that, sends are delayed and recorded; the order is not affected.
- Resend remembers the key for 24 hours. A retry after that could duplicate an email, so retries stop before it.
- The documentation we read does not mention a stamp on the free plan. Confirm it with the first test email, in step 2.

## Amendment (without an email, no account)

Since BR-026 an account works only after a code sent by email. The first consequence above gets worse: without a domain, only the owner of the Resend account can create an account on the demo. D-02 says what to do about it.
