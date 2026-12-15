"""Database adapter: one API over SQLite (dev/tests) and PostgreSQL (prod)."""
import re
import sqlite3
import threading
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"
RETURNING_TABLES = {"users", "workspaces", "projects", "tasks"}


class Result:
    def __init__(self, rows: list, lastrowid: int | None = None) -> None:
        self.rows, self.lastrowid = rows, lastrowid

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows

    def __iter__(self):
        return iter(self.rows)


class Database:
    def __init__(self, url: str = "taskflow.db") -> None:
        self.lock = threading.RLock()
        self.postgres = url.startswith(("postgres://", "postgresql://"))
        if self.postgres:
            import psycopg
            from psycopg.rows import dict_row

            self.conn = psycopg.connect(url, row_factory=dict_row)
            self.IntegrityError = psycopg.errors.IntegrityError
            self.dialect = "postgres"
        else:
            self.conn = sqlite3.connect(url, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON")
            self.IntegrityError = sqlite3.IntegrityError
            self.dialect = "sqlite"

    def execute(self, sql: str, params: tuple = ()) -> Result:
        returning = False
        if self.postgres:
            sql = sql.replace("?", "%s")
            m = re.match(r"\s*INSERT\s+INTO\s+(\w+)", sql, re.I)
            if m and m.group(1).lower() in RETURNING_TABLES and "returning" not in sql.lower():
                sql, returning = sql + " RETURNING id", True
        with self.lock:
            try:
                if self.postgres:
                    cur = self.conn.execute(sql, params)
                    rows = cur.fetchall() if cur.description else []
                    return Result(rows, rows[0]["id"] if returning and rows else None)
                cur = self.conn.execute(sql, params)
                return Result(cur.fetchall() if cur.description else [], cur.lastrowid)
            except Exception:
                self.conn.rollback()
                raise

    def commit(self) -> None:
        with self.lock:
            self.conn.commit()

    def run_script(self, script: str) -> None:
        with self.lock:
            if self.postgres:
                self.conn.execute(script)
            else:
                self.conn.executescript(script)
            self.conn.commit()

    def migrate(self) -> list[str]:
        """Apply pending migrations/<dialect>/NNNN_name.sql files in order."""
        self.run_script("CREATE TABLE IF NOT EXISTS schema_migrations(name TEXT PRIMARY KEY)")
        done = {r["name"] for r in self.execute("SELECT name FROM schema_migrations")}
        applied = []
        for f in sorted((MIGRATIONS / self.dialect).glob("*.sql")):
            if f.name in done:
                continue
            self.run_script(f.read_text())
            self.execute("INSERT INTO schema_migrations(name) VALUES(?)", (f.name,))
            self.commit()
            applied.append(f.name)
        return applied

    def truncate_all(self) -> None:
        """Test helper: wipe all data."""
        names = ["activity", "tasks", "projects", "members", "workspaces", "users"]
        if self.postgres:
            self.run_script(f"TRUNCATE {', '.join(names)} RESTART IDENTITY CASCADE")
        else:
            for n in names:
                self.execute(f"DELETE FROM {n}")
            self.commit()


def connect(url: str = "taskflow.db") -> Database:
    db = Database(url)
    db.migrate()
    return db
