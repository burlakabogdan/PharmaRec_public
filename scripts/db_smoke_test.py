import argparse
import os
import sys


def _mask_dsn(dsn: str) -> str:
    if not dsn:
        return ""
    if "@" not in dsn or "://" not in dsn:
        return "***"
    scheme, rest = dsn.split("://", 1)
    if "@" not in rest:
        return f"{scheme}://***"
    _, hostpart = rest.split("@", 1)
    return f"{scheme}://***@{hostpart}"


def main() -> int:
    parser = argparse.ArgumentParser(description="DB smoke test: connect using DATABASE_URL from .env and list tables")
    parser.add_argument("--schema", default="public")
    args = parser.parse_args()

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    try:
        import psycopg2
        from psycopg2.extras import RealDictCursor
        from src.core.config import get_settings
    except Exception as e:
        print(f"[fail] import error: {e}")
        return 2

    try:
        settings = get_settings()
        dsn = settings.DATABASE_URL
        print(f"[info] DATABASE_URL={_mask_dsn(dsn)}")

        conn = psycopg2.connect(dsn)
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT 1 as ok")
                row = cur.fetchone()
                print(f"[ok] SELECT 1 -> {row['ok']}")

                cur.execute(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = %s
                      AND table_type = 'BASE TABLE'
                    ORDER BY table_name
                    """,
                    (args.schema,),
                )
                tables = [r["table_name"] for r in cur.fetchall()]
                if tables:
                    print(f"[ok] tables in schema '{args.schema}':")
                    for t in tables:
                        print(f"- {t}")
                else:
                    print(f"[warn] no tables found in schema '{args.schema}'")

                expected = {
                    "documents",
                    "nodes",
                    "edges",
                    "quarantine",
                    "execution_logs",
                    "drugs",
                    "lab_units",
                    "lab_indicators",
                    "lab_indicator_reference_ranges",
                    "diseases",
                    "sources",
                    "sources_articles",
                    "sources_raw_texts",
                }
                missing = sorted(expected - set(tables))
                if missing:
                    print("[warn] expected tables missing:")
                    for t in missing:
                        print(f"- {t}")

        finally:
            conn.close()

        print("[done] DB smoke test finished")
        return 0

    except Exception as e:
        print(f"[fail] DB connection/query failed: {e}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
