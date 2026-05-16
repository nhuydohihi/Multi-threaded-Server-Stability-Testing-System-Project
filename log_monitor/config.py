"""
Project 3: Log Monitor Configuration.
"""

from pathlib import Path


# ==================== PATHS ====================
# The current project writes timestamped logs like logs/test_20260515_111745.log.
LOG_DIR = Path("logs")
DATA_DIR = Path("data")
LOG_FILE_PATTERN = "test_*.log"


def get_latest_log_file() -> str:
    """Return the newest test log file, or the next default log path."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_files = sorted(
        LOG_DIR.glob(LOG_FILE_PATTERN),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    if log_files:
        return str(log_files[0])
    return str(LOG_DIR / "test_latest.log")


# File log to monitor.
LOG_FILE_TO_MONITOR = get_latest_log_file()

# Database used to store alert history.
ALERT_DB_PATH = str(DATA_DIR / "alert_history.db")

# ==================== PATTERNS ====================
PATTERNS = {
    "CRITICAL": [
        r"(?i)critical",
        r"(?i)fatal",
        r"(?i)out of memory",
        r"(?i)\boom\b",
        r"(?i)segmentation fault",
        r"(?i)thermal throttling",
        r"(?i)temperature.*critical",
        r"(?i)kernel panic",
    ],
    "ERROR": [
        r"(?i)\berror\b",
        r"(?i)exception",
        r"(?i)\bfailed\b(?!\s*=)",
        r"(?i)failures detected",
        r"(?i)timeout",
        r"(?i)connection refused",
        r"(?i)cannot allocate",
        r"(?i)permission denied",
        r"(?i)no such file",
        r"(?i)zero operations",
        r"(?i)install failed",
    ],
    "WARNING": [
        r"(?i)\bwarning\b",
        r"(?i)\bwarn\b",
        r"(?i)missing",
        r"(?i)slow",
        r"(?i)retry",
        r"(?i)high temperature",
        r"(?i)threshold exceeded",
    ],
    "INFO": [
        r"(?i)successful",
        r"(?i)completed",
        r"(?i)\bpassed\b",
        r"(?i)\bconnected\b",
        r"(?i)exported",
    ],
}

# ==================== ALERT SETTINGS ====================
# Avoid spam: send one alert for the same pattern per cooldown window.
ALERT_COOLDOWN_SECONDS = 60
