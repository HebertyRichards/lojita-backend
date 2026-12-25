# ADR 0002: Postgres on Neon, with SQLAlchemy and Alembic

## Context

The database is empty, so choosing the provider now costs no data migration. The table definitions were never committed: nobody can recreate the database from this repository.

The store reserves stock and records payments for several customers at once (BR-016, BR-017). That needs row locks and transactions.

## Decision

- Use Postgres on Neon, with SQLAlchemy 2 and the psycopg 3 driver in async mode.
- Make every table change an Alembic migration in this repository. Nothing is created by hand in the dashboard.
- The application uses the pooled address (`DATABASE_URL`) and migrations use the direct one (`DATABASE_URL_DIRECT`), as in the [Neon guide](https://neon.com/docs/guides/sqlalchemy).
- Store money as `NUMERIC(10,2)`, never as `float`.

## Alternatives

- **Railway's own Postgres.** It sits on the same network as the API and never needs to wake up. Switch if Neon's pause becomes a nuisance or the free plan is not enough. It costs a new address and a data copy. There, the database shares the same US$ 5 and backups [must be turned on by hand](https://docs.railway.com/databases).

## Rejected alternatives

- **Turso.** It gives more free storage (5 GB against 1 GB) and a longer history. Ruled out by its Python libraries: the SQLAlchemy package is at version 0.2 and supports [only Linux and macOS](https://github.com/tursodatabase/libsql-sqlalchemy), while development happens on Windows. It is SQLite, so money would be stored in cents and there is no row lock.

## Consequences

- Every service that reads or writes data is rewritten on top of repositories.
- The [free plan](https://neon.com/docs/introduction/plans) gives 1 GB and 100 compute hours per month. Above the limit the database stops, and the store with it: a visible failure that loses no data.
- The database sleeps after 5 idle minutes, and the first visit after that takes a little longer.
- The free history goes back 6 hours. Before opening to real customers the store needs its own backup.

## Amendment (a queue in Redis for the stock)

The owner asked whether Redis could work as a queue that releases the stock. The queue is right and Postgres already gives it: the row lock makes requests for the same product wait for each other, inside the same transaction that creates the order (BR-016).

- The stock, the reservation and the queue stay in Postgres.
- The API stops using Redis. It moves to the site, as a cache of public lists that can be lost without harm (frontend ADR 0002).
- Rejected: **the stock count in Redis.** It is faster with thousands of people buying the same product in the same second. Redis and Postgres do not share a transaction, so a failure between the two leaves a unit sold twice or stuck, and nobody notices. It would also be one more paid service that stops sales when it is down. Reconsider only if measurements show customers waiting on the lock.

## Amendment (what the connection needs)

Checked in the documentation before step 2A. Each item fails in a way that is hard to trace, or cannot be undone.

- **Region:** create the Neon project in US East (N. Virginia) and run both Railway services in US East. Neon has São Paulo, but [Railway lists no region in South America](https://docs.railway.com/reference/regions), and each page makes several queries: the distance between API and database counts more than the one to the customer. Neon [does not change the region](https://neon.com/docs/introduction/regions) of an existing project.
- **Pooled address:** set `prepare_threshold=None`. The pooler works per transaction, and psycopg [keeps prepared statements only under certain versions](https://www.psycopg.org/psycopg3/docs/advanced/prepare.html) of the pooler and of its own library.
- **Sleeping database:** the pool tests a connection before using it (`pool_pre_ping`), because Neon closes them when it sleeps.
- **Windows:** psycopg in async mode [refuses the default event loop](https://www.psycopg.org/psycopg3/docs/advanced/async.html). Use the selector one in development. Railway runs Linux and is not affected.
- **Tests:** they run on a separate Neon branch, never on the one the site uses. The free plan allows [10 branches](https://neon.com/docs/introduction/plans).

## Amendment (the tests on GitHub use a Postgres of their own)

Step 2C makes GitHub run the tests on every pull request and on `main`. There, each run starts an empty Postgres 18 in a container and throws it away at the end. The Neon branch for tests is only for the developer's machine, which has no Docker. This narrows the **Tests** item above.

- The Neon project is created with Postgres 18, its [default version](https://neon.com/docs/postgresql/postgres-version-policy), and both places stay on the same one.
- Rejected: **the Neon branch on GitHub too.** It is the closest to the real thing. It needs the address as a secret in a public repository, GitHub [does not hand secrets](https://playwright.dev/docs/ci) to a pull request from a fork, and two runs at the same time would erase each other's data.
- What it costs: the container has no pooler and never sleeps, so the items about the pooled address and the sleeping database are not proven by the tests. They are checked by hand against Neon at the end of step 2A.

## Amendment (two database users, and Neon in step 3A)

The owner creates the Neon project by hand and asked for one access to read and write and another for migrations, with user and password in the variables. All of this, with the first migration and the check by hand against Neon, moves from step 2A to step 3A. Until then the code runs on any Postgres 18.

| User | Can | Used by | Address |
|---|---|---|---|
| `loja_app` | read, insert, update and delete rows | the API | with the pool |
| the project's owner, `neondb_owner` by default | also create, change and drop tables | Alembic, from the owner's machine | direct |

- **The API user is created with SQL, not with the button in the dashboard.** Neon makes every role from the dashboard [a member of `neon_superuser`](https://neon.com/docs/manage/roles#the-neonsuperuser-role), which reads and writes everything and creates other roles.
- **Permissions cover future tables.** `ALTER DEFAULT PRIVILEGES` [applies only to tables created by the role it names](https://neon.com/docs/manage/roles#manage-roles-with-sql), so migrations always run as the same owner. Neon's [read and write example](https://neon.com/docs/manage/database-access#create-a-read-write-role) also grants `CREATE` on the schema; ours does not.
- **The variables are separate parts, not whole addresses:** one host, one database name, and a user and password for each access. The code assembles the address, so a password with `@` or `/` works and the host without `-pooler` is derived instead of typed. This replaces `DATABASE_URL` and `DATABASE_URL_DIRECT`.
- **The API never receives the owner's password.** Its schema does not have those variables, and they are not set on its service in Railway.
- **The tests run as `loja_app`** and create the tables as the owner, so a missing permission fails a test. Neon [copies roles and passwords to a new branch](https://neon.com/docs/manage/branches), so the `tests` branch is created after the user.
- Rejected: **one user for everything.** It is one password less. With it, a hole in the API could drop the tables instead of only touching rows, and nobody would notice the excess until then.
- Rejected: **two whole addresses, as today.** It is what the dashboard gives, ready to copy. But the dashboard offers the owner's address by default: pasted in the wrong variable, everything works and the separation is silently gone.
- Rejected: **migrations started by Railway on each deploy.** It is one manual step less. It would need the owner's password on the API's service.
- What it costs: a password change is done [in each branch](https://neon.com/docs/manage/roles#reset-a-password), and a migration is a step the owner runs before publishing.

## Amendment (Redis comes back for the login)

"The API stops using Redis", in the amendment about the stock queue, holds no more. The API uses it for sessions, attempts, recovery links and confirmation codes (ADR 0003, last amendment). What that amendment says about the stock does not change: the count, the reservation and the queue stay in Postgres.
