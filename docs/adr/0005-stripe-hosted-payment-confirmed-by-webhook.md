# ADR 0005: Stripe-hosted payment, confirmed only by the webhook

## Context

The brief asks for Stripe with a webhook. The [official Python library](https://github.com/stripe/stripe-python) was installed in a test folder (version 17.2.0) and has what is needed: creating a checkout in async mode, expiring one and verifying the webhook signature.

A customer who pays and closes the browser never returns to the site. Someone who did not pay can open the confirmation page by hand. The return to the site proves nothing.

## Decision

- The API creates the order, reserves the stock and opens a Checkout Session with amounts it computed, in cents. The site only redirects.
- The session expires in 30 minutes, Stripe's minimum, together with the reservation (BR-016).
- Return stock only after Stripe confirms the session expired or was closed, never from our own clock.
- The webhook verifies the signature over the original body and stores the event id in a table with a unique key, in the same transaction that changes the order.
- Accept card and Pix. Refunds are made in the Stripe dashboard and arrive through the webhook.

## Alternatives

- **Card form inside the store (Stripe Elements).** Switch if leaving for the Stripe page costs sales. It needs a new screen, more tests and extra security care. The API changes little.

## Rejected alternatives

- **Confirming the order on the return page.** No webhook needed. It marks unpaid orders as paid and loses the order of whoever closed the page.
- **Reserving stock only when the payment is confirmed.** Simpler code. Two customers would pay for the last unit.

## Consequences

- The customer leaves the store for a moment and sees a page that looks like Stripe.
- A misconfigured webhook fails quietly: the money arrives and the order keeps waiting. For that reason the admin highlights orders awaiting payment for more than 35 minutes.
- Stripe repeats and reorders notifications. The code cannot assume they arrive once or in sequence.
- Pix must be enabled on the account. In test mode it [can be simulated](https://docs.stripe.com/payments/pix/accept-a-payment).
- Charging for real requires activating the account with the business details.
