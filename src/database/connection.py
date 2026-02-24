import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
from src.core.config import get_settings

@contextmanager
def get_db_connection():
    settings = get_settings()
    conn = psycopg2.connect(settings.DATABASE_URL)
    try:
        yield conn
    finally:
        conn.close()

@contextmanager
def get_db_cursor(commit=False):
    settings = get_settings()
    conn = psycopg2.connect(settings.DATABASE_URL)
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            yield cur
        if commit:
            conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()
