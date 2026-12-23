# ADR 0001: Site and API on Railway, with the API off the internet

## Context

There are two repositories: `lojita` (Next.js) and `lojita-backend` (FastAPI). The earlier plan put the site on Vercel, as the project brief suggests, and the API on Railway. The owner decided to use only Railway.

With a public API, anyone can call it without going through the site, and the visitor's IP becomes something we cannot trust. On Railway, services in the same project talk over a [private network](https://docs.railway.com/networking/private-networking) at `NAME.railway.internal`.

## Decision

- Publish two services in the same Railway project. Only the site has a public address.
- Give the API no public domain. The site calls it over `http://` on the private network, with the address in `BACKEND_URL`.
- Receive the Stripe webhook on the site, which forwards the body without changing a byte (ADR 0005).
- Forward the visitor's IP from the `X-Real-IP` header, which [Railway fills in](https://docs.railway.com/networking/public-networking/specs-and-limits). The API uses it for rate limits.
- Keep one API, with no microservices.

## Alternatives

- **API with a public domain.** Switch when a mobile app or another system needs to call it. It costs a review of CORS, rate limits and trust in the IP.

## Rejected alternatives

- **Site on Vercel and API on Railway.** The brief suggests it and Vercel is built for Next.js. Refused by the owner, who wants everything in one place. It would also force the API to be public and limit each photo upload to [4.5 MB](https://vercel.com/docs/functions/limitations).
- **Move everything into Next.js and drop the Python API.** One less service to pay for. It would throw away the existing backend and the Python part, which the owner wants to keep.

## Consequences

- Both services share the US$ 5 of usage in the Hobby plan. Railway charges the difference above it, so a spending alert is worth turning on.
- If someone creates a public domain for the API, nothing breaks and it is exposed silently. Check it on every release (step 9 of the PRD).
- If the site is down, the webhook does not arrive either. Stripe retries for up to 3 days, so the order is late but not lost.
- The private network [does not exist during the build](https://docs.railway.com/networking/private-networking/how-it-works). A page that fetches API data at build time fails.
