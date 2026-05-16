import re
from typing import Dict, Optional


def get_ram_test_command(memory_mb: int = 1024, duration_seconds: int = 10) -> str:
    """
    Return a shell command for RAM testing with stress-ng.

    The command allocates memory_mb megabytes for duration_seconds seconds.
    """
    if memory_mb <= 0:
        raise ValueError("memory_mb must be greater than 0")
    if duration_seconds <= 0:
        raise ValueError("duration_seconds must be greater than 0")

    return (
        "if command -v stress-ng >/dev/null 2>&1; then "
        f"stress-ng --vm 1 --vm-bytes {memory_mb}M "
        "--vm-keep --vm-populate "
        f"--timeout {duration_seconds}s --metrics-brief; "
        "else "
        "echo 'stress-ng is not installed' >&2; "
        "exit 127; "
        "fi"
    )


def get_ram_info_command() -> str:
    """Return a command that shows RAM and swap usage with cgroup details when available."""
    return (
        "sh -lc '"
        "free -m; "
        "echo __CGROUP_LIMITS__; "
        "if [ -f /sys/fs/cgroup/memory.max ]; then "
        "printf \"MEMORY_MAX=%s\\n\" \"$(cat /sys/fs/cgroup/memory.max)\"; "
        "printf \"MEMORY_CURRENT=%s\\n\" \"$(cat /sys/fs/cgroup/memory.current)\"; "
        "if [ -f /sys/fs/cgroup/memory.swap.max ]; then "
        "printf \"SWAP_MAX=%s\\n\" \"$(cat /sys/fs/cgroup/memory.swap.max)\"; "
        "fi; "
        "if [ -f /sys/fs/cgroup/memory.swap.current ]; then "
        "printf \"SWAP_CURRENT=%s\\n\" \"$(cat /sys/fs/cgroup/memory.swap.current)\"; "
        "fi; "
        "elif [ -f /sys/fs/cgroup/memory/memory.limit_in_bytes ]; then "
        "printf \"MEMORY_LIMIT_IN_BYTES=%s\\n\" \"$(cat /sys/fs/cgroup/memory/memory.limit_in_bytes)\"; "
        "printf \"MEMORY_USAGE_IN_BYTES=%s\\n\" \"$(cat /sys/fs/cgroup/memory/memory.usage_in_bytes)\"; "
        "if [ -f /sys/fs/cgroup/memory/memory.memsw.limit_in_bytes ]; then "
        "printf \"MEMSW_LIMIT_IN_BYTES=%s\\n\" \"$(cat /sys/fs/cgroup/memory/memory.memsw.limit_in_bytes)\"; "
        "fi; "
        "if [ -f /sys/fs/cgroup/memory/memory.memsw.usage_in_bytes ]; then "
        "printf \"MEMSW_USAGE_IN_BYTES=%s\\n\" \"$(cat /sys/fs/cgroup/memory/memory.memsw.usage_in_bytes)\"; "
        "fi; "
        "fi'"
    )


def get_stress_ng_install_command() -> str:
    """Return a command that installs stress-ng on Ubuntu/Debian."""
    return "apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y stress-ng"


def parse_ram_result(
    stdout: str,
    stderr: str,
    exit_code: Optional[int] = None,
    memory_mb: Optional[int] = None,
) -> Dict:
    """Parse RAM test output from stress-ng."""
    combined_output = f"{stdout}\n{stderr}".lower()

    result = {
        "passed": False,
        "memory_allocated_mb": memory_mb,
        "method": "stress-ng",
        "bogo_ops": None,
        "exit_code": exit_code,
        "error_message": None,
    }

    if "successful run completed" in combined_output:
        result["passed"] = True

    if exit_code is not None and exit_code != 0:
        result["passed"] = False

    vm_match = re.search(r"(?:^|\])\s+vm\s+(\d+(?:\.\d+)?)\s+", combined_output, re.MULTILINE)
    if vm_match:
        result["bogo_ops"] = float(vm_match.group(1))
        if result["bogo_ops"] <= 0:
            result["passed"] = False
            result["error_message"] = "RAM stressor completed zero operations"

    if "cannot allocate memory" in combined_output or "out of memory" in combined_output:
        result["error_message"] = "Out of memory error"
    elif "stress-ng is not installed" in combined_output:
        result["error_message"] = "stress-ng is not installed"
    elif not result["passed"] and not result["error_message"]:
        error_text = stderr.strip() or stdout.strip() or "RAM test did not report success"
        result["error_message"] = error_text[:200]

    return result


def parse_ram_info(info_output: str) -> Dict:
    """Parse output from free -m and prefer cgroup/container limits when available."""
    ram_info = {}
    key_values = {}

    for line in info_output.strip().splitlines():
        stripped = line.strip()
        lower = stripped.lower()

        if lower.startswith("mem:"):
            values = stripped.split()
            if len(values) >= 4:
                ram_info.update(
                    {
                        "total_mb": int(values[1]),
                        "used_mb": int(values[2]),
                        "free_mb": int(values[3]),
                        "available_mb": int(values[6]) if len(values) > 6 and re.fullmatch(r"\d+", values[6]) else 0,
                        "source": "free",
                    }
                )
            continue

        if lower.startswith("swap:"):
            values = stripped.split()
            if len(values) >= 4:
                ram_info.update(
                    {
                        "swap_total_mb": int(values[1]),
                        "swap_used_mb": int(values[2]),
                        "swap_free_mb": int(values[3]),
                    }
                )
            continue

        if "=" in stripped:
            key, value = stripped.split("=", 1)
            key_values[key] = value

    cgroup_info = _parse_cgroup_ram_info(key_values)
    if cgroup_info:
        ram_info.update(cgroup_info)
        ram_info["source"] = "cgroup"

    return ram_info


def _parse_cgroup_ram_info(key_values: Dict[str, str]) -> Dict:
    cgroup_v2 = _build_cgroup_v2_info(key_values)
    if cgroup_v2:
        return cgroup_v2

    cgroup_v1 = _build_cgroup_v1_info(key_values)
    if cgroup_v1:
        return cgroup_v1

    return {}


def _build_cgroup_v2_info(key_values: Dict[str, str]) -> Dict:
    memory_limit = _parse_effective_limit(key_values.get("MEMORY_MAX"))
    memory_current = _parse_non_negative_int(key_values.get("MEMORY_CURRENT"))
    swap_limit = _parse_effective_limit(key_values.get("SWAP_MAX"))
    swap_current = _parse_non_negative_int(key_values.get("SWAP_CURRENT"))

    if memory_limit is None or memory_current is None:
        return {}

    info = {
        "total_mb": _bytes_to_mb(memory_limit),
        "used_mb": _bytes_to_mb(memory_current),
        "free_mb": max(_bytes_to_mb(memory_limit - memory_current), 0),
        "available_mb": max(_bytes_to_mb(memory_limit - memory_current), 0),
    }

    if swap_limit is not None and swap_current is not None:
        info.update(
            {
                "swap_total_mb": _bytes_to_mb(swap_limit),
                "swap_used_mb": _bytes_to_mb(swap_current),
                "swap_free_mb": max(_bytes_to_mb(swap_limit - swap_current), 0),
            }
        )

    return info


def _build_cgroup_v1_info(key_values: Dict[str, str]) -> Dict:
    memory_limit = _parse_effective_limit(key_values.get("MEMORY_LIMIT_IN_BYTES"))
    memory_usage = _parse_non_negative_int(key_values.get("MEMORY_USAGE_IN_BYTES"))
    memsw_limit = _parse_effective_limit(key_values.get("MEMSW_LIMIT_IN_BYTES"))
    memsw_usage = _parse_non_negative_int(key_values.get("MEMSW_USAGE_IN_BYTES"))

    if memory_limit is None or memory_usage is None:
        return {}

    info = {
        "total_mb": _bytes_to_mb(memory_limit),
        "used_mb": _bytes_to_mb(memory_usage),
        "free_mb": max(_bytes_to_mb(memory_limit - memory_usage), 0),
        "available_mb": max(_bytes_to_mb(memory_limit - memory_usage), 0),
    }

    if (
        memsw_limit is not None
        and memsw_usage is not None
        and memsw_limit >= memory_limit
        and memsw_usage >= memory_usage
    ):
        swap_limit = memsw_limit - memory_limit
        swap_usage = memsw_usage - memory_usage
        info.update(
            {
                "swap_total_mb": _bytes_to_mb(swap_limit),
                "swap_used_mb": _bytes_to_mb(swap_usage),
                "swap_free_mb": max(_bytes_to_mb(swap_limit - swap_usage), 0),
            }
        )

    return info


def _parse_effective_limit(value: Optional[str]) -> Optional[int]:
    parsed = _parse_non_negative_int(value)
    if parsed is None:
        return None
    if parsed == 0 or parsed >= 1 << 60:
        return None
    return parsed


def _parse_non_negative_int(value: Optional[str]) -> Optional[int]:
    if value is None:
        return None
    value = value.strip()
    if not re.fullmatch(r"\d+", value):
        return None
    return int(value)


def _bytes_to_mb(value: int) -> int:
    return max(value // (1024 * 1024), 0)
