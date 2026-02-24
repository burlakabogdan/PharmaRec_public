import argparse
import os
import sys
from pathlib import Path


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


def _split_sql_statements(sql_text: str) -> list[str]:
    lines: list[str] = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("--"):
            continue
        lines.append(line)

    cleaned = "\n".join(lines)
    parts = cleaned.split(";")
    return [p.strip() for p in parts if p.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize DB schema from src/database/schema.sql")
    parser.add_argument(
        "--schema-file",
        default=str(Path("src") / "database" / "schema.sql"),
        help="Path to schema.sql",
    )
    parser.add_argument(
        "--schema",
        default="public",
        help="Schema name for table existence check (default: public)",
    )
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

    schema_path = Path(repo_root) / args.schema_file
    if not schema_path.exists():
        print(f"[fail] schema file not found: {schema_path}")
        return 2

    settings = get_settings()
    dsn = settings.DATABASE_URL
    print(f"[info] DATABASE_URL={_mask_dsn(dsn)}")
    print(f"[info] schema_file={schema_path}")

    try:
        conn = psycopg2.connect(dsn)
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Extensions needed by schema.sql
                # - gen_random_uuid() requires pgcrypto
                # - VECTOR(...) requires vector
                cur.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto";')
                cur.execute('CREATE EXTENSION IF NOT EXISTS "vector";')

                sql_text = schema_path.read_text(encoding="utf-8")
                statements = _split_sql_statements(sql_text)

                if not statements:
                    print("[fail] no SQL statements found")
                    return 2

                for stmt in statements:
                    cur.execute(stmt + ";")

            conn.commit()
            print("[ok] schema applied")

            # Verify tables exist
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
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
                print(f"[warn] no tables found in schema '{args.schema}' after applying schema")

            print("[done] DB init finished")
            return 0

        finally:
            conn.close()

    except Exception as e:
        print(f"[fail] DB init failed: {e}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
