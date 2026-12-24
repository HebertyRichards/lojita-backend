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

## Amendment (our own checkout page, by owner decision)

The owner wants the checkout to be a page of our own application. The alternative listed above becomes the decision: the customer never leaves the store, and no Stripe page is used.

- The page, its layout, address, items, total, button and messages are ours. Only the payment fields (card and Pix) are drawn by Stripe inside our page, with our colours and fonts. The card number goes from the browser straight to Stripe and never reaches our servers.
- The API does everything that decides something: it creates the Checkout Session with `ui_mode` set to `elements`, hands the site its client secret, expires it and processes the webhook. The webhook alone is not enough, because someone has to create the charge with the right amount before Stripe has anything to notify.
- The site keeps one public address for the webhook only because the API is not on the internet (ADR 0001). It forwards the original body and decides nothing.
- The reservation does not change: Stripe accepts [30 minutes to 24 hours](https://docs.stripe.com/payments/checkout/managing-limited-inventory?ui=elements) in this mode too, and an open session can be expired by the API.

Rejected in this review:

- **Card fields of our own.** Total control of the look. The card number would pass through our code, with security obligations a small store cannot carry.
- **Payment Intents.** It gives more freedom. Stripe [recommends Checkout Sessions](https://docs.stripe.com/payments/payment-element) for most cases, and Payment Intents [do not expire by themselves](https://docs.stripe.com/payments/checkout-sessions-and-payment-intents-comparison), so returning the stock would depend on our own clock.

What it costs:

- More work and tests in step 7: refused card, bank confirmation, Pix code, expired time, and paying with the keyboard alone.
- The site's security policy must allow [Stripe's addresses](https://docs.stripe.com/security/guide).
- **Not confirmed yet:** the pages we read do not say whether Pix works in this mode. It is the first test of step 7. If it does not, only Pix moves to a Payment Intent, which does [accept it](https://docs.stripe.com/payments/pix/accept-a-payment?payment-ui=elements) with a 30-minute limit.
- By default a Pix payment is limited to about [US$ 3,000, and it can be refunded for 90 days](https://docs.stripe.com/payments/pix).
