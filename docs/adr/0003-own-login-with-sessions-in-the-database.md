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

## Amendment (JWT with rotation, by owner decision)

The owner chose a JWT in cookies over a random session code checked in the database, with all the logic in the Python API. This replaces the second bullet of the Decision and the rejection of JWT. BR-005 was merged into BR-004.

- **Access token:** a JWT signed by the API, valid for 1 hour, with only the account id, the session id and the dates.
- **Refresh token:** a random code, one per device, valid for 7 days and for a single use. Each renewal issues a new access token and a new refresh token, so the cycle goes on while the person uses the store.
- **Reuse:** a refresh token that was already replaced ends that session. Exception: in the first 30 seconds it is only refused, because two tabs can renew together. The one that lost repeats its request with the cookies the other one just received.
- **Cookies:** both are HttpOnly, Secure and SameSite=Lax, written and cleared only by the API. The CSRF token stays, tied to the session, which does not change on renewal.
- **What the database still keeps:** one row per session, with the hash of the current refresh token, its expiry and whether it was ended. Without it there is no way to know that a refresh token was already used, nor to end a session. A hash cannot be turned back into the token, so reading this table does not let anyone in.
- **Checked on every request:** the signature, and then in the database whether the session is open, the account is active and which role it has.

Rejected in this review:

- **JWT with no check in the database.** It saves one query per request. After a sign-out, a password change or an admin being disabled, the old access would keep working for up to 1 hour, which BR-004 and BR-007 forbid.
- **Role inside the JWT.** An admin who was demoted would stay an admin until it expired.

What it costs:

- Whoever gets `JWT_SECRET` can sign a token. It still needs an open session with that id, and changing the secret makes every device renew.
- If the answer to a renewal is lost on the way and the browser tries again after the 30 seconds, the person must sign in again. It fails by denying access.
- Step 2 also tests: renewal after 1 hour, reuse of an old refresh token, two renewals at the same time, and a token signed with another key or algorithm.
