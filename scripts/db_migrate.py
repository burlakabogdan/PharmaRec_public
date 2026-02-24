from __future__ import annotations

import argparse
import os
from pathlib import Path

from alembic import command
from alembic.config import Config


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision", default="head")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    os.chdir(repo_root)

    alembic_ini = repo_root / "alembic.ini"
    if not alembic_ini.exists():
        raise SystemExit(f"alembic.ini not found at: {alembic_ini}")

    cfg = Config(str(alembic_ini))
    command.upgrade(cfg, args.revision)
    print(f"[ok] alembic upgrade -> {args.revision}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
