import re
import shlex
from typing import Dict, Optional


def get_disk_test_command(test_path: str = "/tmp", duration_seconds: int = 10) -> str:
    """
    Return a shell command for Disk I/O testing with stress-ng.

    test_path is used as the temporary directory for the hdd stressor.
    """
    if duration_seconds <= 0:
        raise ValueError("duration_seconds must be greater than 0")

    quoted_path = shlex.quote(test_path)

    return (
        "if command -v stress-ng >/dev/null 2>&1; then "
        f"mkdir -p {quoted_path} && "
        f"stress-ng --temp-path {quoted_path} --hdd 1 --hdd-bytes 256M "
        f"--timeout {duration_seconds}s --metrics-brief; "
        "else "
        "echo 'stress-ng is not installed' >&2; "
        "exit 127; "
        "fi"
    )


def get_disk_usage_command() -> str:
    """Return a command that shows disk usage."""
    return "df -h"


def get_stress_ng_install_command() -> str:
    """Return a command that installs stress-ng on Ubuntu/Debian."""
    return "apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y stress-ng"


def parse_disk_result(
    stdout: str,
    stderr: str,
    exit_code: Optional[int] = None,
) -> Dict:
    """Parse Disk I/O test output from stress-ng."""
    combined_output = f"{stdout}\n{stderr}".lower()

    result = {
        "passed": False,
        "io_rate": None,
        "method": "stress-ng",
        "exit_code": exit_code,
        "error_message": None,
    }

    if "successful run completed" in combined_output:
        result["passed"] = True

    if exit_code is not None and exit_code != 0:
        result["passed"] = False

    rate_match = re.search(r"(\d+(?:\.\d+)?)\s+mb/sec", combined_output)
    if not rate_match:
        rate_match = re.search(r"(\d+(?:\.\d+)?)\s+mb/s", combined_output)
    if rate_match:
        result["io_rate"] = float(rate_match.group(1))

    if "stress-ng is not installed" in combined_output:
        result["error_message"] = "stress-ng is not installed"
    elif not result["passed"]:
        error_text = stderr.strip() or stdout.strip() or "Disk test did not report success"
        result["error_message"] = error_text[:200]

    return result
