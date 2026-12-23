# ADR 0003: Own login, with sessions in the database

## Context

A local test of the current login found a serious defect: the API shares one client between all requests, and after one person signed in, a visitor's request reached the database with that person's identity. The login also drops after 1 hour because nothing renews it, and signing out does not cancel the token.

BR-004, BR-005 and BR-007 require cancelling sessions at once.

## Decision

- Keep accounts and sessions in Postgres. Passwords use bcrypt, hence the 72-byte maximum in BR-003.
- On login, the API generates a random code and stores only its hash. The site delivers the code in an HttpOnly, Secure, SameSite=Lax cookie. Every request looks the session up in the database.
- Read the role and the account state from the database on every request, never from the cookie or a cache.
- Require a CSRF token tied to the session, sent in a header, on every request that writes data.
- Make the password recovery code random, stored as a hash and single use.
- Serve the store and the admin with the same access layer, so it can be reused in other projects, as level 1 of the brief asks.

## Rejected alternatives

- **NextAuth.** The brief names it. It lives in Next.js, and access here is decided by the Python API, so two places would handle login. The project has also [moved to Better Auth](https://better-auth.com/blog/authjs-joins-better-auth).
- **JWT.** It would save the database lookup. Ruled out because it stays valid after a sign-out, or after an admin is disabled, until it expires.

## Consequences

- Login security becomes our job. Step 2 ends only with tests for mixed sessions, cancelled sessions, expired links and rate limits.
- Each request makes one more query, by an indexed key.
- If the database is down, nobody signs in: it fails by denying access.
