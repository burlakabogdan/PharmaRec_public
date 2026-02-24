from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker


def _get_database_url() -> str:
    env_url = os.getenv("DATABASE_URL")
    if env_url:
        return env_url

    repo_root = Path(__file__).resolve().parents[2]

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

    return get_settings().DATABASE_URL


_engine = None
_SessionLocal = None


def get_engine():
    global _engine, _SessionLocal

    if _engine is None:
        url = _get_database_url()
        _engine = create_engine(url, pool_pre_ping=True)
        _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False)

    return _engine


def get_sessionmaker():
    if _SessionLocal is None:
        get_engine()
    return _SessionLocal


@contextmanager
def get_session() -> Session:
    SessionLocal = get_sessionmaker()
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
