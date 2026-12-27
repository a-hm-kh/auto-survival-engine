from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from uuid import uuid4

DEFAULT_DATA_DIR = Path.home() / "AppData" / "Local" / "AutoSurvivalEngine"
DB_PATH = Path(os.environ.get("ASE_DATABASE_PATH", DEFAULT_DATA_DIR / "engine.sqlite3"))


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}


def initialize_database() -> None:
    with connect() as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY, value TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL,
                status TEXT NOT NULL, progress INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                error_message TEXT
            );
            CREATE TABLE IF NOT EXISTS content_projects (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, format TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'idea',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        columns = _columns(connection, "jobs")
        if "attempts" not in columns:
            connection.execute("ALTER TABLE jobs ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0")
        if "max_attempts" not in columns:
            connection.execute("ALTER TABLE jobs ADD COLUMN max_attempts INTEGER NOT NULL DEFAULT 3")
        connection.execute(
            "INSERT OR IGNORE INTO app_settings (key, value) VALUES ('automation_paused', 'false')"
        )
        # A running job has no live worker after a process restart. Return it to the queue.
        connection.execute(
            """UPDATE jobs SET status='queued', error_message='Recovered after application restart',
            updated_at=CURRENT_TIMESTAMP WHERE status='running'"""
        )


def get_setting(key: str, default: str | None = None) -> str | None:
    with connect() as connection:
        row = connection.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with connect() as connection:
        connection.execute(
            """INSERT INTO app_settings (key, value, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=CURRENT_TIMESTAMP""",
            (key, value),
        )


def fetch_jobs(limit: int = 20) -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            """SELECT id, kind, title, status, progress, attempts, max_attempts,
            created_at, updated_at, error_message FROM jobs
            ORDER BY CASE status WHEN 'running' THEN 0 WHEN 'queued' THEN 1 ELSE 2 END,
            created_at DESC LIMIT ?""", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def create_project(title: str, format: str) -> dict:
    project_id = str(uuid4())
    with connect() as connection:
        connection.execute(
            "INSERT INTO content_projects (id, title, format) VALUES (?, ?, ?)",
            (project_id, title.strip(), format),
        )
        row = connection.execute(
            """SELECT id, title, format, status, created_at, updated_at
            FROM content_projects WHERE id = ?""", (project_id,)
        ).fetchone()
    return dict(row)


def fetch_projects(limit: int = 50) -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            """SELECT id, title, format, status, created_at, updated_at
            FROM content_projects ORDER BY created_at DESC LIMIT ?""", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def create_job(kind: str, title: str) -> dict:
    job_id = str(uuid4())
    with connect() as connection:
        connection.execute(
            "INSERT INTO jobs (id, kind, title, status) VALUES (?, ?, ?, 'queued')",
            (job_id, kind, title.strip()),
        )
        row = connection.execute(
            """SELECT id, kind, title, status, progress, attempts, max_attempts,
            created_at, updated_at, error_message FROM jobs WHERE id = ?""", (job_id,)
        ).fetchone()
    return dict(row)


def update_job_status(job_id: str, status: str, progress: int | None = None,
                      error_message: str | None = None) -> dict | None:
    with connect() as connection:
        existing = connection.execute("SELECT id FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not existing:
            return None
        if progress is None:
            connection.execute(
                """UPDATE jobs SET status = ?, error_message = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?""", (status, error_message, job_id)
            )
        else:
            connection.execute(
                """UPDATE jobs SET status = ?, progress = ?, error_message = ?,
                updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
                (status, progress, error_message, job_id),
            )
        row = connection.execute(
            """SELECT id, kind, title, status, progress, attempts, max_attempts,
            created_at, updated_at, error_message FROM jobs WHERE id = ?""", (job_id,)
        ).fetchone()
    return dict(row)


def cancel_job(job_id: str) -> dict | None:
    with connect() as connection:
        connection.execute(
            """UPDATE jobs SET status='cancelled', error_message=NULL,
            updated_at=CURRENT_TIMESTAMP WHERE id=? AND status IN ('queued','paused','running')""",
            (job_id,),
        )
        row = connection.execute(
            """SELECT id, kind, title, status, progress, attempts, max_attempts,
            created_at, updated_at, error_message FROM jobs WHERE id=?""", (job_id,)
        ).fetchone()
    return dict(row) if row else None


def retry_job(job_id: str) -> dict | None:
    with connect() as connection:
        connection.execute(
            """UPDATE jobs SET status='queued', progress=0, attempts=0, error_message=NULL,
            updated_at=CURRENT_TIMESTAMP WHERE id=? AND status IN ('failed','cancelled')""",
            (job_id,),
        )
        row = connection.execute(
            """SELECT id, kind, title, status, progress, attempts, max_attempts,
            created_at, updated_at, error_message FROM jobs WHERE id=?""", (job_id,)
        ).fetchone()
    return dict(row) if row else None
