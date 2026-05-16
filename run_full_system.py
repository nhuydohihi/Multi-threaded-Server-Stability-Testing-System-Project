#!/usr/bin/env python3
"""
Run Full System: server stability tests plus log monitoring in one command.
"""

import argparse
import sys
import time
from pathlib import Path

# Fix encoding for Windows terminal output.
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Add project root to import path.
sys.path.insert(0, str(Path(__file__).parent))

from config import SERVERS, get_test_config
from logger import setup_logger
from log_monitor.monitor import LogMonitor
from main import ServerStabilityTester


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run server stability tests and log monitoring together.",
    )
    parser.add_argument("--ram-mb", type=int, help="Override RAM test allocation in MB.")
    parser.add_argument("--cpu-duration", type=int, help="Override CPU test duration in seconds.")
    parser.add_argument("--ram-duration", type=int, help="Override RAM test duration in seconds.")
    parser.add_argument("--disk-duration", type=int, help="Override Disk test duration in seconds.")
    parser.add_argument("--disk-path", help="Override disk test path.")

    parser.add_argument("--cpu-off", action="store_true", help="Disable CPU test.")
    parser.add_argument("--ram-off", action="store_true", help="Disable RAM test.")
    parser.add_argument("--disk-off", action="store_true", help="Disable Disk test.")
    parser.add_argument("--cpu-on", action="store_true", help="Force-enable CPU test.")
    parser.add_argument("--ram-on", action="store_true", help="Force-enable RAM test.")
    parser.add_argument("--disk-on", action="store_true", help="Force-enable Disk test.")
    return parser


def build_overrides(args: argparse.Namespace) -> dict:
    return {
        "ram_mb": args.ram_mb,
        "cpu_duration": args.cpu_duration,
        "ram_duration": args.ram_duration,
        "disk_duration": args.disk_duration,
        "disk_path": args.disk_path,
        "cpu_enabled": _resolve_enabled(args.cpu_on, args.cpu_off),
        "ram_enabled": _resolve_enabled(args.ram_on, args.ram_off),
        "disk_enabled": _resolve_enabled(args.disk_on, args.disk_off),
    }


def _resolve_enabled(force_on: bool, force_off: bool):
    if force_on and force_off:
        raise ValueError("Conflicting flags: cannot enable and disable the same test at once.")
    if force_on:
        return True
    if force_off:
        return False
    return None


def print_profile_summary(test_config: dict):
    print("=" * 60)
    print("FULL SYSTEM: Server Test + Log Monitor")
    print("=" * 60)
    print(
        "Config: "
        f"CPU={test_config['cpu']['duration_seconds']}s/{'on' if test_config['cpu']['enabled'] else 'off'}, "
        f"RAM={test_config['ram']['memory_mb']}MB for {test_config['ram']['duration_seconds']}s/"
        f"{'on' if test_config['ram']['enabled'] else 'off'}, "
        f"Disk={test_config['disk']['duration_seconds']}s at {test_config['disk']['test_path']}/"
        f"{'on' if test_config['disk']['enabled'] else 'off'}"
    )


def main():
    parser = build_arg_parser()
    args = parser.parse_args()

    try:
        test_config = get_test_config(build_overrides(args))
    except ValueError as exc:
        parser.error(str(exc))

    print_profile_summary(test_config)

    app_logger = setup_logger()
    run_id = app_logger.run_id
    print(f"Log file: {app_logger.log_file}")
    print(f"Run ID: {run_id}")

    monitor = LogMonitor(log_file_path=app_logger.log_file, run_id=run_id)
    monitor.start()

    time.sleep(0.5)

    print("\n" + "=" * 60)
    print("Running Project 1: Server Stability Test")
    print("=" * 60)

    tester = ServerStabilityTester(SERVERS, test_config, logger=app_logger)
    summary = tester.run_full_test_suite()

    time.sleep(2)

    print("\n" + "=" * 60)
    print("MONITOR STATISTICS")
    print("=" * 60)

    stats = monitor.get_stats(hours=1)
    print(f"  CRITICAL: {stats['CRITICAL']}")
    print(f"  ERROR:    {stats['ERROR']}")
    print(f"  WARNING:  {stats['WARNING']}")
    print(f"  INFO:     {stats['INFO']}")

    recent = monitor.get_recent_alerts(10)
    if recent:
        print(f"\nRecent alerts ({len(recent)} latest):")
        for alert in recent:
            print(f"  {alert['timestamp'][:19]} | [{alert['level']}] {alert['pattern_name']}")

    monitor.stop()
    print("\nFull system completed!")

    if summary is None:
        sys.exit(1)


if __name__ == "__main__":
    main()
