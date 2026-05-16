"""
Core log monitor for watching a log file in real time.
Auto-detects new log files created by main.py and switches to them.
"""

import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Optional

from .alert_manager import AlertManager
from .config import ALERT_DB_PATH, LOG_FILE_TO_MONITOR, get_latest_log_file, LOG_DIR, LOG_FILE_PATTERN
from .database import AlertDatabase
from .pattern_matcher import PatternMatcher

# How often (seconds) to check for a newer log file in the directory.
_NEW_FILE_CHECK_INTERVAL = 2.0


class LogMonitor:
    """Watch a log file, match notable lines, store alerts, and notify."""

    def __init__(self, log_file_path: Optional[str] = None, run_id: Optional[str] = None):
        self.log_file_path = log_file_path or LOG_FILE_TO_MONITOR
        self.run_id = run_id
        self.matcher = PatternMatcher()
        self.alert_manager = AlertManager()
        self.db = AlertDatabase(ALERT_DB_PATH)
        self.is_running = False
        self.monitor_thread: Optional[threading.Thread] = None
        self._session_alerts = []
        self._session_lock = threading.Lock()

        log_path = Path(self.log_file_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        if not log_path.exists():
            log_path.touch()
            print(f"[Monitor] Created log file: {self.log_file_path}")

    def _get_newest_log(self) -> Optional[str]:
        """Return the newest log file path, or None if the directory is empty."""
        log_files = sorted(
            LOG_DIR.glob(LOG_FILE_PATTERN),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        return str(log_files[0]) if log_files else None

    def _tail_file(self, callback: Optional[Callable[[str], None]] = None):
        """Follow the log file and process newly appended lines.

        Periodically checks if a newer log file has appeared; when one
        is detected, the monitor closes the old file and switches to
        the new one automatically.
        """
        print(f"[Monitor] Watching: {self.log_file_path}")
        print("[Monitor] Press Ctrl+C to stop\n")

        current_path = self.log_file_path
        log_file = open(current_path, "r", encoding="utf-8", errors="replace")
        # Read from beginning — process existing content on startup

        last_check = time.time()

        try:
            while self.is_running:
                line = log_file.readline()

                if line:
                    line = line.strip()
                    if line:
                        self._process_line(line)
                        if callback:
                            callback(line)
                    continue  # keep draining lines before checking for new file

                # No new line — check for a newer log file periodically
                now = time.time()
                if now - last_check >= _NEW_FILE_CHECK_INTERVAL:
                    last_check = now
                    newest = self._get_newest_log()
                    if newest and newest != current_path:
                        log_file.close()
                        current_path = newest
                        self.log_file_path = newest
                        log_file = open(current_path, "r", encoding="utf-8", errors="replace")
                        # Read from the beginning of the new file
                        print(f"\n[Monitor] New log file detected -> {current_path}")

                time.sleep(0.1)
        finally:
            log_file.close()

    def _process_line(self, line: str):
        """Process one log line."""
        match = self.matcher.match_line(line)
        if not match:
            return

        level, pattern = match
        context = self.matcher.extract_error_context(line)
        self._record_session_alert(level, pattern, line, context)
        self.db.save_alert(level, pattern, line, context, run_id=self.run_id)
        self.alert_manager.send_all(level, pattern, line, context)

    def _record_session_alert(self, level: str, pattern: str, line: str, context: dict):
        """Store alert details for the current monitor session only."""
        created_at = datetime.now()
        alert = {
            "run_id": self.run_id,
            "timestamp": created_at.strftime("%Y-%m-%d %H:%M:%S"),
            "level": level,
            "pattern_name": pattern,
            "line_content": line,
            "error_context": context,
            "_created_at": created_at,
        }

        with self._session_lock:
            self._session_alerts.append(alert)

    def start(self, callback: Optional[Callable[[str], None]] = None):
        """Start monitoring in a background thread."""
        if self.is_running:
            print("[Monitor] Already running")
            return

        self.is_running = True
        self.monitor_thread = threading.Thread(
            target=self._tail_file,
            args=(callback,),
            daemon=True,
        )
        self.monitor_thread.start()
        print(f"[Monitor] Started monitoring: {self.log_file_path}")

    def stop(self):
        """Stop monitoring and wait briefly for the thread to exit."""
        self.is_running = False
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=2)
        print("[Monitor] Stopped")

    def get_stats(self, hours: int = 24, session_only: bool = True):
        """Return alert statistics for the current session by default."""
        if not session_only:
            return self.db.get_stats(hours)

        cutoff = datetime.now() - timedelta(hours=hours)
        stats = {"CRITICAL": 0, "ERROR": 0, "WARNING": 0, "INFO": 0}

        with self._session_lock:
            alerts = list(self._session_alerts)

        for alert in alerts:
            if alert["_created_at"] > cutoff:
                stats[alert["level"]] = stats.get(alert["level"], 0) + 1

        return stats

    def get_recent_alerts(self, limit: int = 20, session_only: bool = True):
        """Return recent alerts for the current session by default."""
        if not session_only:
            return self.db.get_recent_alerts(limit)

        with self._session_lock:
            recent_alerts = list(self._session_alerts[-limit:])

        formatted_alerts = []
        for alert in reversed(recent_alerts):
            formatted_alerts.append(
                {
                    key: value
                    for key, value in alert.items()
                    if key != "_created_at"
                }
            )

        return formatted_alerts
