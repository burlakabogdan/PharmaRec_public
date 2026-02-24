import re
import os
import sys
from importlib import metadata
from pathlib import Path

from uuid import uuid4


def _extract_name(requirement_line: str) -> str:
    s = (requirement_line or "").strip()
    # Remove environment markers and options (basic handling)
    s = s.split(";", 1)[0].strip()
    s = s.split("--", 1)[0].strip()

    # Strip extras and version specifiers
    name = re.split(r"[<>=!~\s\[]", s, 1)[0].strip()
    return name


def pin_requirements(requirements_path: Path) -> int:
    print(f"[pin_requirements] python={sys.executable}")
    if getattr(sys, "base_prefix", sys.prefix) == sys.prefix:
        print("[pin_requirements] WARNING: looks like you're NOT running inside a virtualenv. Results may be incomplete.")

    lines = requirements_path.read_text(encoding="utf-8").splitlines()

    missing: list[str] = []
    updated: list[str] = []

    for line in lines:
        raw = line.rstrip("\n")
        stripped = raw.strip()

        if not stripped or stripped.startswith("#"):
            updated.append(raw)
            continue

        name = _extract_name(stripped)
        if not name:
            updated.append(raw)
            continue

        try:
            version = metadata.version(name)
        except metadata.PackageNotFoundError:
            missing.append(name)
            updated.append(raw)
            continue
        except Exception:
            missing.append(name)
            updated.append(raw)
            continue

        updated.append(f"{name}=={version}")

    tmp_path = requirements_path.with_name(f"{requirements_path.name}.{uuid4().hex}.tmp")
    tmp_path.write_text("\n".join(updated) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp_path, requirements_path)

    if missing:
        print("[pin_requirements] Missing packages (left unchanged):")
        for m in missing:
            print(f"- {m}")
        return 1

    print("[pin_requirements] requirements.txt pinned successfully")
    return 0


if __name__ == "__main__":
    repo_root = Path(__file__).resolve().parents[1]
    req_path = repo_root / "requirements.txt"
    raise SystemExit(pin_requirements(req_path))
