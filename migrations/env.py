from alembic import context
from sqlalchemy import create_engine, pool

from config.env import get_env
from models.account import Account  # noqa: F401
from models.base import Base


def run_migrations() -> None:
    engine = create_engine(
        get_env().database_url_direct.get_secret_value(), poolclass=pool.NullPool
    )
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()


run_migrations()
