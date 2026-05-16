"""
SQLite database manager for alert history.
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


class AlertDatabase:
    """Store and query log monitor alert history."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        """Create database tables if they do not exist."""
        with self._connect() as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT,
                    timestamp TEXT NOT NULL,
                    level TEXT NOT NULL,
                    pattern_name TEXT,
                    line_content TEXT,
                    error_context TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            cursor.execute("PRAGMA table_info(alerts)")
            columns = [row[1] for row in cursor.fetchall()]
            if "run_id" not in columns:
                cursor.execute("ALTER TABLE alerts ADD COLUMN run_id TEXT")

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS daily_stats (
                    date TEXT PRIMARY KEY,
                    critical_count INTEGER DEFAULT 0,
                    error_count INTEGER DEFAULT 0,
                    warning_count INTEGER DEFAULT 0,
                    info_count INTEGER DEFAULT 0
                )
                """
            )

        print(f"[DB] Initialized: {self.db_path}")

    def save_alert(
        self,
        level: str,
        pattern_name: str,
        line_content: str,
        context: Optional[dict] = None,
        run_id: Optional[str] = None,
    ):
        """Save one alert and update daily counters."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        today = datetime.now().strftime("%Y-%m-%d")
        context_json = json.dumps(context, ensure_ascii=False) if context else None

        col_map = {
            "CRITICAL": "critical_count",
            "ERROR": "error_count",
            "WARNING": "warning_count",
            "INFO": "info_count",
        }
        col = col_map.get(level, "info_count")

        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO alerts (
                    run_id,
                    timestamp,
                    level,
                    pattern_name,
                    line_content,
                    error_context
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    timestamp,
                    level,
                    pattern_name,
                    line_content[:500],
                    context_json,
                ),
            )

            cursor.execute(
                f"""
                INSERT INTO daily_stats (date, {col})
                VALUES (?, 1)
                ON CONFLICT(date) DO UPDATE SET {col} = {col} + 1
                """,
                (today,),
            )

    def get_recent_alerts(self, limit: int = 20, run_id: Optional[str] = None) -> List[Dict]:
        """Return the most recent alerts."""
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            if run_id:
                cursor.execute(
                    """
                    SELECT *
                    FROM alerts
                    WHERE run_id = ?
                    ORDER BY timestamp DESC
                    LIMIT ?
                    """,
                    (run_id, limit),
                )
            else:
                cursor.execute(
                    """
                    SELECT *
                    FROM alerts
                    ORDER BY timestamp DESC
                    LIMIT ?
                    """,
                    (limit,),
                )
            alerts = [dict(row) for row in cursor.fetchall()]

        for alert in alerts:
            if alert.get("error_context"):
                alert["error_context"] = json.loads(alert["error_context"])

        return alerts

    def get_stats(self, hours: int = 24, run_id: Optional[str] = None) -> Dict:
        """Return alert counts grouped by severity for the last N hours."""
        stats = {"CRITICAL": 0, "ERROR": 0, "WARNING": 0, "INFO": 0}

        with self._connect() as conn:
            cursor = conn.cursor()
            if run_id:
                cursor.execute(
                    """
                    SELECT level, COUNT(*) as count
                    FROM alerts
                    WHERE timestamp > datetime('now', ?)
                      AND run_id = ?
                    GROUP BY level
                    """,
                    (f"-{hours} hours", run_id),
                )
            else:
                cursor.execute(
                    """
                    SELECT level, COUNT(*) as count
                    FROM alerts
                    WHERE timestamp > datetime('now', ?)
                    GROUP BY level
                    """,
                    (f"-{hours} hours",),
                )

            for level, count in cursor.fetchall():
                stats[level] = count

        return stats
