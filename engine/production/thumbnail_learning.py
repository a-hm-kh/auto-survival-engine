"""Conservative, auditable learning from YouTube thumbnail reach reports.

The module never changes a published thumbnail. It stores which variant was applied
and imports official daily reach-report rows for descriptive, non-causal comparisons.
"""
from __future__ import annotations

import csv
import io
import math
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "private_data" / "thumbnail_learning.sqlite3"
VALID_VARIANTS = {"curiosity", "contrast", "minimal"}


def _db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    existing = conn.execute("PRAGMA table_info(applied_thumbnails)").fetchall()
    if existing and not any(column["name"] == "id" for column in existing):
        conn.execute("ALTER TABLE applied_thumbnails RENAME TO applied_thumbnails_legacy")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS applied_thumbnails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            video_id TEXT NOT NULL,
            project_id TEXT NOT NULL,
            variant TEXT NOT NULL,
            title TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )
    """)
    legacy = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='applied_thumbnails_legacy'"
    ).fetchone()
    if legacy:
        conn.execute("""
            INSERT INTO applied_thumbnails
                (video_id, project_id, variant, title, applied_at)
            SELECT video_id, project_id, variant, title, applied_at
            FROM applied_thumbnails_legacy
        """)
        conn.execute("DROP TABLE applied_thumbnails_legacy")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_applied_thumbnail_video_time ON applied_thumbnails(video_id, applied_at)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS imported_reports (
            report_id TEXT PRIMARY KEY,
            imported_at TEXT NOT NULL,
            imported_rows INTEGER NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS reach_daily (
            video_id TEXT NOT NULL,
            report_date TEXT NOT NULL,
            impressions INTEGER NOT NULL,
            ctr REAL NOT NULL,
            imported_at TEXT NOT NULL,
            PRIMARY KEY(video_id, report_date)
        )
    """)
    conn.commit()
    return conn


def record_applied_thumbnail(video_id: str, project_id: str, variant: str,
                             title: str, applied_at: datetime | None = None) -> dict[str, Any]:
    if not video_id or len(video_id) > 20:
        raise ValueError("Invalid video ID.")
    if variant not in VALID_VARIANTS:
        raise ValueError("Unknown thumbnail variant.")
    now = (applied_at or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
    conn = _db()
    with conn:
        conn.execute(
            "INSERT INTO applied_thumbnails (video_id,project_id,variant,title,applied_at) VALUES(?,?,?,?,?)",
            (video_id, project_id, variant, title[:160], now),
        )
    conn.close()
    return {"recorded": True, "video_id": video_id, "variant": variant,
            "applied_at": now}


def has_imported_report(report_id: str) -> bool:
    conn = _db()
    try:
        row = conn.execute(
            "SELECT 1 FROM imported_reports WHERE report_id=?",
            (report_id,),
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def import_reach_csv(csv_text: str, report_id: str | None = None) -> dict[str, Any]:
    """Import official YouTube Reporting API channel reach CSV rows."""
    if not csv_text or len(csv_text.encode("utf-8")) > 20 * 1024 * 1024:
        raise ValueError("Reach report is empty or exceeds 20 MB.")
    reader = csv.DictReader(io.StringIO(csv_text.lstrip("\\ufeff")))
    required = {"video_id", "date", "video_thumbnail_impressions",
                "video_thumbnail_impressions_ctr"}
    fields = set(reader.fieldnames or [])
    if not required.issubset(fields):
        raise ValueError("CSV must contain video_id, date, video_thumbnail_impressions and video_thumbnail_impressions_ctr.")
    imported = 0
    ignored = 0
    now = datetime.now(timezone.utc).isoformat()
    conn = _db()
    already_imported = False
    with conn:
        if report_id:
            previous = conn.execute(
                "SELECT imported_rows FROM imported_reports WHERE report_id=?",
                (report_id,),
            ).fetchone()
            already_imported = previous is not None
        if not already_imported:
            for row in reader:
                video_id = (row.get("video_id") or "").strip()
                date_value = (row.get("date") or "").strip()
                try:
                    impressions = int(float(row["video_thumbnail_impressions"]))
                    ctr = float(row["video_thumbnail_impressions_ctr"])
                    datetime.strptime(date_value, "%Y-%m-%d")
                    if not video_id or len(video_id) > 20 or impressions < 0 or not 0 <= ctr <= 100:
                        raise ValueError
                    if ctr > 1:
                        ctr /= 100.0
                except (TypeError, ValueError, KeyError):
                    ignored += 1
                    continue
                conn.execute("""
                    INSERT OR REPLACE INTO reach_daily
                    (video_id, report_date, impressions, ctr, imported_at)
                    VALUES(?,?,?,?,?)
                """, (video_id, date_value, impressions, ctr, now))
                imported += 1
            if report_id:
                conn.execute(
                    "INSERT OR REPLACE INTO imported_reports VALUES(?,?,?)",
                    (report_id, now, imported),
                )
    conn.close()
    if already_imported:
        return {"imported_rows": 0, "ignored_rows": 0,
                "already_imported": True, "report_id": report_id}
    return {"imported_rows": imported, "ignored_rows": ignored,
            "already_imported": False, "report_id": report_id}


def learning_summary(min_impressions: int = 5000,
                     min_videos: int = 3) -> dict[str, Any]:
    """Return descriptive variant comparisons; never call them causal or auto-apply."""
    conn = _db()
    rows = conn.execute("""
        SELECT a.variant, r.video_id, r.impressions, r.ctr
        FROM reach_daily r
        JOIN applied_thumbnails a ON a.id = (
            SELECT a2.id
            FROM applied_thumbnails a2
            WHERE a2.video_id = r.video_id
              AND date(a2.applied_at) < r.report_date
              AND NOT EXISTS (
                  SELECT 1 FROM applied_thumbnails a3
                  WHERE a3.video_id = r.video_id
                    AND a3.applied_at > a2.applied_at
                    AND date(a3.applied_at) <= r.report_date
              )
            ORDER BY a2.applied_at DESC
            LIMIT 1
        )
    """).fetchall()
    conn.close()
    by_variant: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"impressions": 0, "weighted_clicks": 0.0, "videos": set(), "days": 0}
    )
    for row in rows:
        item = by_variant[row["variant"]]
        item["impressions"] += int(row["impressions"])
        item["weighted_clicks"] += int(row["impressions"]) * float(row["ctr"])
        item["videos"].add(row["video_id"])
        item["days"] += 1

    results = []
    for variant, item in by_variant.items():
        impressions = item["impressions"]
        ctr = item["weighted_clicks"] / impressions if impressions else None
        enough = impressions >= min_impressions and len(item["videos"]) >= min_videos
        # A rough binomial standard error is descriptive only; it is not a causal CI.
        standard_error = (math.sqrt(ctr * (1 - ctr) / impressions)
                          if impressions and ctr is not None else None)
        results.append({
            "variant": variant,
            "impressions": impressions,
            "weighted_ctr": round(ctr, 5) if ctr is not None else None,
            "approx_standard_error": round(standard_error, 5) if standard_error is not None else None,
            "video_count": len(item["videos"]),
            "report_rows": item["days"],
            "evidence_status": "minimum_sample_met" if enough else "insufficient_sample",
        })
    results.sort(key=lambda x: (x["weighted_ctr"] is not None,
                                x["weighted_ctr"] or 0), reverse=True)
    return {
        "variants": results,
        "minimums": {"impressions_per_variant": min_impressions, "videos_per_variant": min_videos},
        "recommendation": "descriptive_only",
        "automatic_changes": False,
        "limitations": (
            "Variants are observed across different videos, not randomized A/B tests. "
            "Topic, title, audience, traffic source and publication age can confound CTR. "
            "Do not interpret these rankings as proof that a thumbnail design caused better performance."
        ),
    }
