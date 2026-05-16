import re
from typing import Dict, Optional


def get_cpu_test_command(duration_seconds: int = 10) -> str:
    """
    Return a shell command for CPU testing.

    The command prefers stress-ng when it is installed. If stress-ng is not
    available, it falls back to a simple yes-based CPU load test.
    """
    if duration_seconds <= 0:
        raise ValueError("duration_seconds must be greater than 0")

    return (
        "if command -v stress-ng >/dev/null 2>&1; then "
        f"stress-ng --cpu 0 --cpu-method all --timeout {duration_seconds}s --metrics-brief; "
        "else "
        "workers=$(nproc); "
        "pids=\"\"; "
        "for i in $(seq 1 \"$workers\"); do "
        "yes > /dev/null & pids=\"$pids $!\"; "
        "done; "
        f"sleep {duration_seconds}; "
        "kill $pids >/dev/null 2>&1; "
        "wait $pids 2>/dev/null; "
        "echo \"fallback cpu test completed\" && "
        "echo \"workers: $workers\"; "
        "fi"
    )


def get_stress_ng_install_command() -> str:
    """Return a command that installs stress-ng on Ubuntu/Debian."""
    return "apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y stress-ng"


def parse_cpu_result(stdout: str, stderr: str, exit_code: Optional[int] = None) -> Dict:
    """Parse CPU test output from stress-ng or the fallback command."""
    combined_output = f"{stdout}\n{stderr}".lower()

    result = {
        "passed": False,
        "method": None,
        "workers": None,
        "bogo_ops": None,
        "exit_code": exit_code,
        "error_message": None,
    }

    if "successful run completed" in combined_output:
        result["passed"] = True
        result["method"] = "stress-ng"

    if "fallback cpu test completed" in combined_output:
        result["passed"] = True
        result["method"] = "fallback-yes"

    bogo_match = re.search(r"(\d+(?:\.\d+)?)\s+bogo ops/s", combined_output)
    if bogo_match:
        result["bogo_ops"] = float(bogo_match.group(1))

    workers_match = re.search(r"workers:\s*(\d+)", combined_output)
    if workers_match:
        result["workers"] = int(workers_match.group(1))

    if exit_code is not None and exit_code not in (0, 124):
        result["passed"] = False

    if not result["passed"]:
        error_text = stderr.strip() or stdout.strip() or "CPU test did not report success"
        result["error_message"] = error_text[:200]

    return result
