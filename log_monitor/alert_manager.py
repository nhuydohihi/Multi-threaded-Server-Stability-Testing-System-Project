"""
Alert delivery helpers for the log monitor.
"""

import time
from typing import Dict, Tuple

from .config import ALERT_COOLDOWN_SECONDS


class AlertManager:
    """Print alerts with a cooldown to avoid repeated console spam."""

    def __init__(self):
        self.last_sent: Dict[Tuple[str, str], float] = {}

    def _is_on_cooldown(self, level: str, pattern: str) -> bool:
        key = (level, pattern)
        last_sent_at = self.last_sent.get(key, 0)
        return time.time() - last_sent_at < ALERT_COOLDOWN_SECONDS

    def _mark_sent(self, level: str, pattern: str):
        self.last_sent[(level, pattern)] = time.time()

    @staticmethod
    def _format_message(level: str, pattern: str, line: str, context: dict) -> str:
        return (
            f"[{level}] Log alert\n"
            f"Pattern: {pattern}\n"
            f"Line: {line[:500]}\n"
            f"Context: {context}"
        )

    def send_all(self, level: str, pattern: str, line: str, context: dict):
        """Print an alert message to the console."""
        if self._is_on_cooldown(level, pattern):
            return

        message = self._format_message(level, pattern, line, context)
        print(message)
        self._mark_sent(level, pattern)
