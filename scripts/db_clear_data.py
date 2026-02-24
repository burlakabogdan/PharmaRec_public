import argparse
import os
import sys
import re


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


def _count_rows(cur, *, schema: str, table: str) -> int | None:
    try:
        cur.execute(f"SELECT COUNT(*) AS cnt FROM {schema}.{table}")
        row = cur.fetchone()
        return int(row["cnt"]) if row and "cnt" in row else None
    except Exception:
        return None


def _print_counts(cur, *, schema: str, tables: list[str], label: str) -> None:
    print(f"[info] {label}")
    for t in tables:
        cnt = _count_rows(cur, schema=schema, table=t)
        if cnt is None:
            print(f"- {t}: n/a")
        else:
            print(f"- {t}: {cnt}")


def _validate_identifier(name: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name or ""))


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Clear data in Postgres using DATABASE_URL from .env. "
            "Default mode clears only ingest/graph runtime tables."
        )
    )
    parser.add_argument(
        "--mode",
        choices=["graph", "full"],
        default="graph",
        help="graph = documents/nodes/edges/quarantine/execution_logs; full = also clears catalog tables",
    )
    parser.add_argument("--schema", default="public")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be executed but do not modify the database",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Skip interactive confirmation",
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

    settings = get_settings()
    dsn = settings.DATABASE_URL
    print(f"[info] DATABASE_URL={_mask_dsn(dsn)}")

    if not _validate_identifier(args.schema):
        print(f"[fail] invalid schema name: {args.schema!r}")
        return 2

    graph_tables = [
        "execution_logs",
        "quarantine",
        "edges",
        "nodes",
        "documents",
    ]

    catalog_tables = [
        "sources_raw_texts",
        "sources_articles",
        "sources",
        "lab_indicator_reference_ranges",
        "lab_indicators",
        "lab_units",
        "drugs",
        "diseases",
    ]

    try:
        conn = psycopg2.connect(dsn)
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = %s
                      AND table_type = 'BASE TABLE'
                    """,
                    (args.schema,),
                )
                existing = {r["table_name"] for r in (cur.fetchall() or [])}

                if args.mode == "graph":
                    tables = graph_tables
                else:
                    tables = sorted(existing)

                missing = [t for t in tables if t not in existing]
                if missing and args.mode == "graph":
                    print("[warn] requested tables not found in schema; will skip:")
                    for t in missing:
                        print(f"- {t}")

                existing_tables = [t for t in tables if t in existing]
                qualified_tables = [f"{args.schema}.{t}" for t in existing_tables]

                if not qualified_tables:
                    print("[warn] no matching tables to clear")
                    return 0

                if not args.yes and not args.dry_run:
                    print("[warn] This will permanently delete data from these tables:")
                    for t in existing_tables:
                        print(f"- {t}")
                    expected = "WIPE" if args.mode == "full" else "CLEAR"
                    resp = input(f"Type '{expected}' to confirm: ").strip()
                    if resp != expected:
                        print("[abort] confirmation not provided")
                        return 3

                truncate_sql = f"TRUNCATE TABLE {', '.join(qualified_tables)} RESTART IDENTITY CASCADE"

                _print_counts(cur, schema=args.schema, tables=tables, label="row counts before")

                print(f"[info] SQL: {truncate_sql};")
                if args.dry_run:
                    print("[done] dry-run only; no changes applied")
                    return 0

                cur.execute(truncate_sql + ";")

            conn.commit()

            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                _print_counts(cur, schema=args.schema, tables=tables, label="row counts after")

            print("[done] data cleared")
            return 0

        finally:
            conn.close()

    except Exception as e:
        print(f"[fail] DB operation failed: {e}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
