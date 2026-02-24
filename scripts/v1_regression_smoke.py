import os
import subprocess
import sys
from pathlib import Path


def _run_step(*, repo_root: Path, env: dict, args: list[str]) -> int:
    proc = subprocess.run(
        args,
        cwd=str(repo_root),
        env=env,
        text=True,
    )
    return int(proc.returncode or 0)


def main() -> int:
    repo_root = Path(__file__).resolve().parents[1]

    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")

    # Avoid external embedding calls during smoke.
    env["OPENAI_API_KEY"] = ""
    env["EMBEDDING_PROVIDER"] = ""

    py = sys.executable

    steps = [
        [py, str(repo_root / "scripts" / "db_smoke_test.py")],
        [py, str(repo_root / "scripts" / "biomarker_seed.py")],
        [py, str(repo_root / "scripts" / "ingest_smoke_test.py")],
        [py, str(repo_root / "scripts" / "catalog_smoke_test.py")],
        [py, str(repo_root / "scripts" / "recommend_structured_smoke_test.py")],
    ]

    for i, args in enumerate(steps, start=1):
        print(f"[step {i}/{len(steps)}] {' '.join(args[1:])}")
        rc = _run_step(repo_root=repo_root, env=env, args=args)
        if rc != 0:
            print(f"[fail] step {i} failed (exit={rc})")
            return rc

    print("[ok] v1 regression smoke passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
