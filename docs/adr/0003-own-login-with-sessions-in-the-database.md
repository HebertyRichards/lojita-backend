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

## Amendment (a cookie that marks the login, by owner decision)

The page cannot read the two login cookies, so it asked for the session on every visit and every visitor got a 401. The owner wants a 401 only when a login expired or ended.

- The API writes a third cookie, `signed_in=1`, together with the refresh token, with the same 7 days, and clears it with the other two. It is not HttpOnly, so the page can read it.
- Without it the site makes no request. With it, `/api/auth/session` answers 200, or 401 when the access expired, and the site renews.
- It has no secret and opens nothing. Someone who writes it by hand only gets the 401.

Rejected: answering 200 to a visitor. It keeps the log clean, but still spends one request per visit to say that nobody is there.

## Amendment (sessions in Redis and confirmed accounts, by owner decision)

The owner reviewed the code and refused three tables that existed only for the login: sessions, attempts and recovery links. The owner also asked for no account id in what the browser receives, and for accounts that work only after the email is confirmed (BR-026). Nothing was published yet, so no data moves.

- **Redis** keeps the three, and the confirmation codes, each with its own expiry. Nothing has to be cleaned up by hand.
- **The account** gets columns for facts about the person: when the email was confirmed, the last sign-in, and `session_version`.
- **The cookies carry a random code** that names the session. The account id exists only on the server. The old JWT could not be used to enter another account, because it is signed and the session was checked too, but it showed the id for no reason.
- **Ending every session** is raising `session_version`: a session with an older number opens nothing. It happens in Postgres, in the same transaction that changes the password or disables the account.
- **The refresh token is signed.** Without that, whoever knew the code of a session could send any made-up refresh token and the API would take it for a stolen one and end the session.
- **Redis down means nobody signs in.** The public pages stay open.

Rejected in this review:

- **Everything in cookies, nothing on the server.** It needs no Redis. A copied login would keep working after the sign-out and after a password change, a used refresh token would work again, and an attacker would erase the counter of attempts by deleting a cookie.
- **Columns on the account for the session and the attempts.** One column holds one session, so signing in on the phone would sign the computer out. The attempts also count by address, which is not an account.
- **The three tables.** They worked and survived a restart. It was a lot of structure for data that expires in minutes or days, and every attempt wrote to Postgres.
- **Confirming with the code alone.** Someone could sign up with another person's email. That person would receive the code, type it and confirm an account whose password belongs to the intruder.

What it costs:

- One more service that stops the login when it is down, on the same US$ 5 (frontend ADR 0002 has the price of the memory).
- If Redis restarts without saving to disk, everyone signs in again, links and codes stop working and the counters of attempts go back to zero. No account or order is lost.
- When the memory is full, Redis must refuse new data (`noeviction`) instead of dropping keys: a dropped counter would let an attacker go on. So the site's cache, which prefers to drop keys, goes in another Redis or keeps itself small. In either case the site never erases the whole Redis, only its own keys. To be settled in step 4.
- Changing `JWT_SECRET` now signs everyone out, instead of only making each device renew.

## Amendment (how long a login lasts, by owner decision)

The owner asked for the 1-hour access to stay and for a refresh token with no end, erased only by a sign-out or a new deploy. After the trade-off was shown, the owner accepted a limit that starts again at each renewal.

- **Customer:** 30 days without use.
- **Admin and founder:** 7 days without use, as before, because a copied login of theirs does more harm.
- **A new role ends every session of the account** (BR-006), as disabling it does. Otherwise a login a customer forgot on another computer up to 30 days ago would open the admin area without a password. The next login brings the limit of the new role.
- **A deploy signs nobody out.** The sessions are in Redis, apart from the API, and that Redis saves to disk, so its restart signs nobody out either. To sign everyone out on purpose, change `JWT_SECRET`.

Rejected in this review:

- **A refresh token with no end.** A login forgotten on a borrowed computer would stay open for ever, and abandoned sessions would pile up in Redis until it was full and nobody could sign in. Chrome also [ends any cookie after 400 days](https://developer.chrome.com/blog/cookie-max-age-expires).
- **Erasing the sessions at each deploy.** Every fix would sign out everyone, including who is paying, and a month without a deploy would clean nothing.
- **One session cookie, with no JWT and no renewal.** Less code, since every request already asks Redis. It would lose the sign that a login was copied: a refresh token used twice.

What it costs:

- Whoever copies a login keeps it while they use it, if the owner of the account never opens the store on that device again. Changing the password ends it.
- Whoever gets a new role signs in once more on each device, and a recovery link they had asked for stops working.

What the Redis of the API needs, from step 3A on:

- **A volume, `appendonly yes` and `appendfsync everysec`.** With them Redis [loses about one second of writes](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) when it falls. Snapshots alone can lose the last minutes, which would bring back a session that had just ended.
- **A restart tried on the published service.** [Railway's page about Redis](https://docs.railway.com/databases/redis) does not say whether its template has a volume or saves to disk, so the settings are checked there instead of assumed.
- This replaces "if Redis restarts without saving to disk" in the costs of the previous amendment: that happens only on a developer's computer or if the volume is lost.
