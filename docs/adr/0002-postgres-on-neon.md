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
