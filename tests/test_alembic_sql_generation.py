import os
import subprocess
import sys
import unittest
from pathlib import Path


class TestAlembicSqlGeneration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo_root = Path(__file__).resolve().parents[1]
        cls.alembic_ini = cls.repo_root / "alembic.ini"

    def _run_alembic(self, args: list[str]) -> str:
        env = os.environ.copy()
        env["DATABASE_URL"] = "postgresql://postgres:postgres@localhost:5432/postgres"

        proc = subprocess.run(
            [sys.executable, "-m", "alembic", "-c", str(self.alembic_ini), *args],
            cwd=str(self.repo_root),
            env=env,
            capture_output=True,
            text=True,
        )

        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        self.assertEqual(
            proc.returncode,
            0,
            msg=f"alembic command failed: {' '.join(args)}\n{out}",
        )
        return out

    def test_upgrade_head_sql_contains_expected_ddl(self):
        out = self._run_alembic(["upgrade", "head", "--sql"])
        u = out.upper()

        self.assertIn('CREATE EXTENSION IF NOT EXISTS "PGCRYPTO"'.upper(), u)
        self.assertIn('CREATE EXTENSION IF NOT EXISTS "VECTOR"'.upper(), u)

        self.assertIn("CREATE TABLE IF NOT EXISTS DOCUMENTS", u)
        self.assertIn("CREATE TABLE IF NOT EXISTS NODES", u)
        self.assertIn("CREATE TABLE IF NOT EXISTS EDGES", u)
        self.assertIn("CREATE TABLE IF NOT EXISTS QUARANTINE", u)
        self.assertIn("CREATE TABLE IF NOT EXISTS EXECUTION_LOGS", u)

    def test_downgrade_sql_contains_expected_drops(self):
        out = self._run_alembic(["downgrade", "0001_initial_schema:base", "--sql"])
        u = out.upper()

        self.assertIn("DROP TABLE IF EXISTS EXECUTION_LOGS", u)
        self.assertIn("DROP TABLE IF EXISTS QUARANTINE", u)
        self.assertIn("DROP TABLE IF EXISTS EDGES", u)
        self.assertIn("DROP TABLE IF EXISTS NODES", u)
        self.assertIn("DROP TABLE IF EXISTS DOCUMENTS", u)


if __name__ == "__main__":
    unittest.main()
