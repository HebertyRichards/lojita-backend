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
