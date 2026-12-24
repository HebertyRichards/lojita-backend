# ADR 0007: Shipping through Melhor Envio

## Context

The checkout has to charge shipping and the customer has to follow the delivery (BR-025). The owner accepts no fixed cost besides Railway for now, and the store has no contract with a carrier.

## Decision

- Quote, buy the label and receive the tracking through Melhor Envio, from one client module in the API. The site never calls it.
- Use only its [test environment](https://docs.melhorenvio.com.br/docs/sandbox.md) until the store opens. It has a fictitious balance, so generating labels costs nothing.
- Generate labels from our own admin area. The [notifications](https://docs.melhorenvio.com.br/docs/webhooks.md) of posted and delivered come only for labels created through our application.
- Receive those notifications on a route of the site that forwards the body untouched, as with Stripe (ADR 0001), and verify the signature in the API.
- Keep the [access and refresh tokens](https://docs.melhorenvio.com.br/docs/autenticacao-1.md) of our application encrypted in the database and renew them before they expire. They last 30 and 45 days.
- Quote again on the server when the order is placed, and keep the carrier, service, price and estimated time on the order.

## Rejected alternatives

- **Correios directly.** No company in between. [Tracking covers only packages under the sender's own contract](https://www.correios.com.br/atendimento/developers), and the store has none.
- **A fixed price for everyone.** No integration at all. The store would lose money on distant deliveries or charge too much on near ones, and an admin would type every tracking code. It stays only as the fallback when the quote does not answer.

## Consequences

- The [integration is free](https://melhorenvio.com.br/blog/frete-e-logistica/api-de-frete/), according to the company, and each real label is paid. That cost starts in step 10 and is covered by the shipping the customer pays.
- Every product needs weight and package size, or it cannot be quoted.
- If nobody renews the access for 45 days, the owner must authorise the application again. Until then the checkout charges the fixed price: the sale goes on with a possible loss, so the log and the admin area must show it.
- Real use needs [their approval](https://docs.melhorenvio.com.br/docs/verificacao.md), and commercial shipments need an invoice key (D-07).
- Name, CPF and address of the customer go to Melhor Envio and to the carrier. The privacy notice must say so before the store opens.
