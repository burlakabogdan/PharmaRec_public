from __future__ import annotations

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool


# this is the Alembic Config object, which provides access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def _get_database_url() -> str:
    env_url = os.getenv("DATABASE_URL")
    if env_url:
        return env_url

    repo_root = Path(__file__).resolve().parents[1]

    try:
        from dotenv import dotenv_values

        env_path = repo_root / ".env"
        if env_path.exists():
            values = dotenv_values(env_path)
            file_url = values.get("DATABASE_URL")
            if file_url:
                return str(file_url)
    except Exception:
        pass

    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    from src.core.config import get_settings

    settings = get_settings()
    return settings.DATABASE_URL


def _inject_url() -> None:
    url = _get_database_url()
    config.set_main_option("sqlalchemy.url", url)


# add your model's MetaData object here for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
#
# Schema-first by default. If ORM models exist, we expose metadata for dev autogenerate.
try:
    from src.database.orm_models import Base

    target_metadata = Base.metadata
except Exception:
    target_metadata = None


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""

    _inject_url()
    url = config.get_main_option("sqlalchemy.url")

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""

    _inject_url()

    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
