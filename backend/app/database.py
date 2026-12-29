from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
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
                payload TEXT NOT NULL DEFAULT '{}',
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
            CREATE TABLE IF NOT EXISTS story_bibles (
                project_id TEXT PRIMARY KEY REFERENCES content_projects(id) ON DELETE CASCADE,
                setting TEXT NOT NULL DEFAULT '',
                protagonist TEXT NOT NULL DEFAULT '',
                survival_rules TEXT NOT NULL DEFAULT '',
                tone_and_style TEXT NOT NULL DEFAULT '',
                continuity_notes TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS story_days (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES content_projects(id) ON DELETE CASCADE,
                day_number INTEGER NOT NULL CHECK(day_number BETWEEN 1 AND 100),
                batch_number INTEGER NOT NULL CHECK(batch_number BETWEEN 1 AND 10),
                title TEXT NOT NULL DEFAULT '',
                narration TEXT NOT NULL DEFAULT '',
                visual_prompts TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'draft',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(project_id, day_number)
            );
            CREATE INDEX IF NOT EXISTS idx_story_days_project_batch
                ON story_days(project_id, batch_number, day_number);
            CREATE TABLE IF NOT EXISTS research_runs (
                id TEXT PRIMARY KEY, queries_json TEXT NOT NULL, result_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS scene_plans (
                project_id TEXT NOT NULL REFERENCES content_projects(id) ON DELETE CASCADE,
                day_number INTEGER NOT NULL CHECK(day_number BETWEEN 1 AND 100),
                plan_json TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(project_id, day_number)
            );
            CREATE TABLE IF NOT EXISTS trend_scan_history (
                id TEXT PRIMARY KEY, result_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS niche_scans (
                id TEXT PRIMARY KEY, result_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS analytics_snapshots (
                id TEXT PRIMARY KEY, start_date TEXT NOT NULL, end_date TEXT NOT NULL,
                report_json TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        columns = _columns(connection, "jobs")
        if "payload" not in columns:
            connection.execute("ALTER TABLE jobs ADD COLUMN payload TEXT NOT NULL DEFAULT '{}'")
        if "attempts" not in columns:
            connection.execute("ALTER TABLE jobs ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0")
        if "max_attempts" not in columns:
            connection.execute("ALTER TABLE jobs ADD COLUMN max_attempts INTEGER NOT NULL DEFAULT 3")
        connection.execute(
            "INSERT OR IGNORE INTO app_settings (key, value) VALUES ('automation_paused', 'false')"
        )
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


def create_job(kind: str, title: str, payload: dict | None = None) -> dict:
    job_id = str(uuid4())
    with connect() as connection:
        connection.execute(
            "INSERT INTO jobs (id, kind, title, payload, status) VALUES (?, ?, ?, ?, 'queued')",
            (job_id, kind, title.strip(), json.dumps(payload or {}, ensure_ascii=False)),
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
            """SELECT id, kind, title, payload, status, progress, attempts, max_attempts,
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
            """SELECT id, kind, title, payload, status, progress, attempts, max_attempts,
            created_at, updated_at, error_message FROM jobs WHERE id=?""", (job_id,)
        ).fetchone()
    return dict(row) if row else None


def save_story_bible(project_id: str, data: dict) -> dict | None:
    fields = ("setting", "protagonist", "survival_rules", "tone_and_style", "continuity_notes")
    values = [data.get(field, "") for field in fields]
    with connect() as connection:
        exists = connection.execute(
            "SELECT id FROM content_projects WHERE id=?", (project_id,)
        ).fetchone()
        if not exists:
            return None
        connection.execute(
            """INSERT INTO story_bibles
            (project_id, setting, protagonist, survival_rules, tone_and_style, continuity_notes)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(project_id) DO UPDATE SET
            setting=excluded.setting, protagonist=excluded.protagonist,
            survival_rules=excluded.survival_rules, tone_and_style=excluded.tone_and_style,
            continuity_notes=excluded.continuity_notes, updated_at=CURRENT_TIMESTAMP""",
            (project_id, *values),
        )
        row = connection.execute(
            "SELECT * FROM story_bibles WHERE project_id=?", (project_id,)
        ).fetchone()
    return dict(row)


def fetch_story_bible(project_id: str) -> dict | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT * FROM story_bibles WHERE project_id=?", (project_id,)
        ).fetchone()
    return dict(row) if row else None


def save_story_day(project_id: str, day_number: int, title: str, narration: str,
                   visual_prompts: list[str], status: str = "draft") -> dict | None:
    if not 1 <= day_number <= 100:
        raise ValueError("day_number must be between 1 and 100")
    if status not in {"draft", "review", "approved"}:
        raise ValueError("status must be draft, review, or approved")
    day_id = str(uuid4())
    batch_number = ((day_number - 1) // 10) + 1
    with connect() as connection:
        exists = connection.execute(
            "SELECT id FROM content_projects WHERE id=?", (project_id,)
        ).fetchone()
        if not exists:
            return None
        connection.execute(
            """INSERT INTO story_days
            (id, project_id, day_number, batch_number, title, narration, visual_prompts, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(project_id, day_number) DO UPDATE SET
            title=excluded.title, narration=excluded.narration,
            visual_prompts=excluded.visual_prompts, status=excluded.status,
            updated_at=CURRENT_TIMESTAMP""",
            (day_id, project_id, day_number, batch_number, title.strip(), narration,
             json.dumps(visual_prompts, ensure_ascii=False), status),
        )
        row = connection.execute(
            "SELECT * FROM story_days WHERE project_id=? AND day_number=?",
            (project_id, day_number),
        ).fetchone()
    result = dict(row)
    result["visual_prompts"] = json.loads(result["visual_prompts"])
    return result


def fetch_story_days(project_id: str, batch_number: int | None = None) -> list[dict]:
    query = "SELECT * FROM story_days WHERE project_id=?"
    params: list = [project_id]
    if batch_number is not None:
        query += " AND batch_number=?"
        params.append(batch_number)
    query += " ORDER BY day_number"
    with connect() as connection:
        rows = connection.execute(query, params).fetchall()
    results = []
    for row in rows:
        item = dict(row)
        item["visual_prompts"] = json.loads(item["visual_prompts"])
        results.append(item)
    return results



def save_scene_plan(project_id: str, day_number: int, plan: dict) -> dict | None:
    with connect() as connection:
        exists = connection.execute(
            "SELECT id FROM story_days WHERE project_id=? AND day_number=?",
            (project_id, day_number),
        ).fetchone()
        if not exists:
            return None
        connection.execute(
            """INSERT INTO scene_plans (project_id, day_number, plan_json)
            VALUES (?, ?, ?)
            ON CONFLICT(project_id, day_number) DO UPDATE SET
            plan_json=excluded.plan_json, updated_at=CURRENT_TIMESTAMP""",
            (project_id, day_number, json.dumps(plan, ensure_ascii=False)),
        )
        row = connection.execute(
            "SELECT plan_json, updated_at FROM scene_plans WHERE project_id=? AND day_number=?",
            (project_id, day_number),
        ).fetchone()
    return {**json.loads(row["plan_json"]), "updated_at": row["updated_at"]} if row else None


def fetch_scene_plans(project_id: str, batch_number: int | None = None) -> list[dict]:
    query = """SELECT scene_plans.plan_json, scene_plans.updated_at
        FROM scene_plans JOIN story_days USING(project_id, day_number)
        WHERE scene_plans.project_id=?"""
    params: list = [project_id]
    if batch_number is not None:
        query += " AND story_days.batch_number=?"
        params.append(batch_number)
    query += " ORDER BY scene_plans.day_number"
    with connect() as connection:
        rows = connection.execute(query, params).fetchall()
    return [{**json.loads(row["plan_json"]), "updated_at": row["updated_at"]} for row in rows]


def claim_next_job(available_kinds: list[str]) -> dict | None:
    if not available_kinds:
        return None
    placeholders = ",".join("?" for _ in available_kinds)
    with connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        paused = connection.execute(
            "SELECT value FROM app_settings WHERE key='automation_paused'"
        ).fetchone()
        if paused and paused["value"] == "true":
            return None
        row = connection.execute(
            f"""SELECT id FROM jobs WHERE status='queued' AND kind IN ({placeholders})
            ORDER BY created_at ASC LIMIT 1""",
            available_kinds,
        ).fetchone()
        if row is None:
            return None
        job_id = row["id"]
        changed = connection.execute(
            """UPDATE jobs SET status='running', attempts=attempts+1,
            error_message=NULL, updated_at=CURRENT_TIMESTAMP
            WHERE id=? AND status='queued'""",
            (job_id,),
        ).rowcount
        if changed != 1:
            return None
        claimed = connection.execute(
            """SELECT id, kind, title, payload, status, progress, attempts, max_attempts,
            created_at, updated_at, error_message FROM jobs WHERE id=?""",
            (job_id,),
        ).fetchone()
    return dict(claimed) if claimed else None


def update_running_job(job_id: str, progress: int) -> bool:
    with connect() as connection:
        changed = connection.execute(
            """UPDATE jobs SET progress=?, updated_at=CURRENT_TIMESTAMP
            WHERE id=? AND status='running'""",
            (max(0, min(99, progress)), job_id),
        ).rowcount
    return changed == 1


def finish_running_job(job_id: str, status: str, error_message: str | None = None) -> bool:
    if status not in {"completed", "failed"}:
        raise ValueError("Worker can only finish a job as completed or failed")
    with connect() as connection:
        changed = connection.execute(
            """UPDATE jobs SET status=?, progress=?, error_message=?,
            updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='running'""",
            (status, 100 if status == "completed" else 0, error_message, job_id),
        ).rowcount
    return changed == 1


def is_job_cancelled(job_id: str) -> bool:
    with connect() as connection:
        row = connection.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()
    return row is None or row["status"] == "cancelled"



def save_research_run(queries: list[str], result: dict) -> str:
    from uuid import uuid4
    run_id = str(uuid4())
    with connect() as connection:
        connection.execute(
            "INSERT INTO research_runs (id, queries_json, result_json) VALUES (?, ?, ?)",
            (run_id, json.dumps(queries, ensure_ascii=False),
             json.dumps(result, ensure_ascii=False)),
        )
        connection.execute(
            """DELETE FROM research_runs WHERE id NOT IN
            (SELECT id FROM research_runs ORDER BY created_at DESC LIMIT 30)"""
        )
    return run_id


def fetch_research_runs(limit: int = 20) -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            """SELECT id, queries_json, result_json, created_at FROM research_runs
            ORDER BY created_at DESC LIMIT ?""", (limit,)
        ).fetchall()
    return [{
        "id": row["id"],
        "queries": json.loads(row["queries_json"]),
        "result": json.loads(row["result_json"]),
        "created_at": row["created_at"],
    } for row in rows]


def save_analytics_snapshot(start_date: str, end_date: str, report: dict) -> str:
    snapshot_id = str(uuid4())
    with connect() as connection:
        connection.execute(
            "INSERT INTO analytics_snapshots (id, start_date, end_date, report_json) VALUES (?, ?, ?, ?)",
            (snapshot_id, start_date, end_date, json.dumps(report, ensure_ascii=False)),
        )
        connection.execute(
            """DELETE FROM analytics_snapshots WHERE id NOT IN
            (SELECT id FROM analytics_snapshots ORDER BY created_at DESC LIMIT 30)"""
        )
    return snapshot_id


def fetch_analytics_snapshots(limit: int = 8) -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            """SELECT id, start_date, end_date, created_at FROM analytics_snapshots
            ORDER BY created_at DESC LIMIT ?""", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]



def fetch_latest_analytics_snapshot() -> dict | None:
    with connect() as connection:
        row = connection.execute(
            """SELECT id, start_date, end_date, report_json, created_at
            FROM analytics_snapshots ORDER BY created_at DESC LIMIT 1"""
        ).fetchone()
    if not row:
        return None
    return {
        "id": row["id"],
        "start_date": row["start_date"],
        "end_date": row["end_date"],
        "report": json.loads(row["report_json"]),
        "created_at": row["created_at"],
    }



def save_niche_scan(result: dict) -> str:
    scan_id = str(uuid4())
    with connect() as connection:
        connection.execute(
            "INSERT INTO niche_scans (id, result_json) VALUES (?, ?)",
            (scan_id, json.dumps(result, ensure_ascii=False)),
        )
        connection.execute(
            """DELETE FROM niche_scans WHERE id NOT IN
            (SELECT id FROM niche_scans ORDER BY created_at DESC LIMIT 20)"""
        )
    return scan_id


def fetch_niche_scans(limit: int = 10) -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            """SELECT id, result_json, created_at FROM niche_scans
            ORDER BY created_at DESC LIMIT ?""", (limit,)
        ).fetchall()
    return [{
        "id": row["id"],
        "result": json.loads(row["result_json"]),
        "created_at": row["created_at"],
    } for row in rows]



def save_trend_scan(result: dict) -> str:
    scan_id = str(uuid4())
    with connect() as connection:
        created_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        connection.execute(
            "INSERT INTO trend_scan_history (id, result_json, created_at) VALUES (?, ?, ?)",
            (scan_id, json.dumps(result, ensure_ascii=False), created_at),
        )
        connection.execute(
            """DELETE FROM trend_scan_history WHERE id NOT IN
            (SELECT id FROM trend_scan_history ORDER BY created_at DESC LIMIT 50)"""
        )
    return scan_id


def fetch_trend_scans(limit: int = 20) -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            """SELECT id, result_json, created_at FROM trend_scan_history
            ORDER BY created_at DESC LIMIT ?""", (limit,)
        ).fetchall()
    return [{
        "id": row["id"],
        "result": json.loads(row["result_json"]),
        "created_at": row["created_at"],
    } for row in rows]
