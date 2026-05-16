#!/usr/bin/env python3
"""
Server Stability Test System.

Runs CPU, RAM, and Disk tests on multiple Linux servers over SSH.
"""

from datetime import datetime

from config import SERVERS, get_test_config
from logger import setup_logger
from result_collector import ResultCollector
from ssh_manager import MultiThreadSSHManager
from test_modules import cpu_test, disk_test, ram_test


class ServerStabilityTester:
    def __init__(self, servers_config, test_config, logger=None):
        self.servers_config = servers_config
        self.test_config = test_config
        self.ssh_manager = MultiThreadSSHManager(servers_config)
        self.logger = logger
        self.run_id = getattr(logger, "run_id", datetime.now().strftime("%Y%m%d_%H%M%S"))
        self.collector = ResultCollector(run_id=self.run_id)

    def _log(self, level: str, message: str):
        if self.logger:
            getattr(self.logger, level)(message)

    def _connection_by_server_name(self):
        return {connection.name: connection for connection in self.ssh_manager.connections}

    def run_pre_checks(self):
        print("\n" + "=" * 60)
        print("STEP 1: Running pre-checks on all servers")
        print("=" * 60)
        self._log("info", "STEP 1: Running pre-checks on all servers")

        check_cmd = "command -v stress-ng >/dev/null 2>&1 && echo installed || echo not_installed"
        results = self.ssh_manager.run_test_on_all(
            "precheck-stress-ng",
            check_cmd,
            timeout=10,
            run_id=self.run_id,
        )
        connections = self._connection_by_server_name()

        for result in results:
            server = result["server"]
            if "installed" in result["stdout"] and "not_installed" not in result["stdout"]:
                print(f"  [OK] {server}: stress-ng installed")
                self._log("info", f"{server}: stress-ng installed")
                continue

            print(f"  [WARN] {server}: stress-ng missing, installing...")
            self._log("warning", f"{server}: stress-ng missing, installing")
            connection = connections.get(server)
            if not connection:
                print(f"  [FAIL] {server}: no active SSH connection found")
                self._log("error", f"{server}: no active SSH connection found")
                continue

            install_cmd = "apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y stress-ng"
            install_result = connection.execute_command(install_cmd, timeout=180)
            if install_result["success"]:
                print(f"  [OK] {server}: stress-ng installed")
                self._log("info", f"{server}: stress-ng installed successfully")
            else:
                print(f"  [FAIL] {server}: {install_result['stderr'][:160]}")
                self._log("error", f"{server}: stress-ng install failed: {install_result['stderr'][:300]}")

        return results

    def run_cpu_test(self):
        print("\n" + "=" * 60)
        print("STEP 2: Running CPU Stability Test")
        print("=" * 60)
        self._log("info", "STEP 2: Running CPU Stability Test")

        duration = self.test_config["cpu"]["duration_seconds"]
        command = cpu_test.get_cpu_test_command(duration)
        results = self.ssh_manager.run_test_on_all(
            "CPU_Test",
            command,
            timeout=duration + 15,
            run_id=self.run_id,
        )

        for result in results:
            parsed = cpu_test.parse_cpu_result(
                result["stdout"],
                result["stderr"],
                result.get("exit_code"),
            )
            result["parsed"] = parsed
            status = "PASSED" if parsed["passed"] else "FAILED"
            method = parsed.get("method") or "unknown"
            bogo_ops = parsed.get("bogo_ops") or "N/A"
            print(f"  [{status}] {result['server']} - method={method}, bogo_ops={bogo_ops}")
            self._log(
                "info" if parsed["passed"] else "error",
                f"CPU_Test {result['server']}: {status}, method={method}, bogo_ops={bogo_ops}",
            )

        self.collector.add_batch_results(results)
        return results

    def run_ram_test(self):
        print("\n" + "=" * 60)
        print("STEP 3: Running RAM Stability Test")
        print("=" * 60)
        self._log("info", "STEP 3: Running RAM Stability Test")

        info_results = self.ssh_manager.run_test_on_all(
            "RAM_Info",
            ram_test.get_ram_info_command(),
            timeout=10,
            run_id=self.run_id,
        )

        for result in info_results:
            ram_info = ram_test.parse_ram_info(result["stdout"])
            total = ram_info.get("total_mb", "N/A")
            available = ram_info.get("available_mb", "N/A")
            swap_total = ram_info.get("swap_total_mb")
            swap_used = ram_info.get("swap_used_mb")
            swap_free = ram_info.get("swap_free_mb")

            message = f"RAM_Info {result['server']}: total={total}MB, available={available}MB"
            print_message = f"  [INFO] {result['server']} - total={total}MB, available={available}MB"

            if swap_total is not None:
                swap_parts = [f"swap_total={swap_total}MB"]
                if swap_used is not None:
                    swap_parts.append(f"swap_used={swap_used}MB")
                if swap_free is not None:
                    swap_parts.append(f"swap_free={swap_free}MB")
                swap_text = ", ".join(swap_parts)
                print_message = f"{print_message}, {swap_text}"
                message = f"{message}, {swap_text}"

            print(print_message)
            self._log("info", message)

        memory_mb = self.test_config["ram"]["memory_mb"]
        duration = self.test_config["ram"]["duration_seconds"]
        command = ram_test.get_ram_test_command(memory_mb, duration)
        results = self.ssh_manager.run_test_on_all(
            "RAM_Test",
            command,
            timeout=duration + 15,
            run_id=self.run_id,
        )

        for result in results:
            parsed = ram_test.parse_ram_result(
                result["stdout"],
                result["stderr"],
                result.get("exit_code"),
                memory_mb,
            )
            result["parsed"] = parsed
            status = "PASSED" if parsed["passed"] else "FAILED"
            print(f"  [{status}] {result['server']} - allocated={memory_mb}MB")
            self._log(
                "info" if parsed["passed"] else "error",
                f"RAM_Test {result['server']}: {status}, allocated={memory_mb}MB",
            )

        self.collector.add_batch_results(results)
        return results

    def run_disk_test(self):
        print("\n" + "=" * 60)
        print("STEP 4: Running Disk I/O Test")
        print("=" * 60)
        self._log("info", "STEP 4: Running Disk I/O Test")

        disk_config = self.test_config["disk"]
        duration = disk_config["duration_seconds"]
        test_path = disk_config.get("test_path", "/tmp")
        command = disk_test.get_disk_test_command(test_path=test_path, duration_seconds=duration)
        results = self.ssh_manager.run_test_on_all(
            "Disk_Test",
            command,
            timeout=duration + 15,
            run_id=self.run_id,
        )

        for result in results:
            parsed = disk_test.parse_disk_result(
                result["stdout"],
                result["stderr"],
                result.get("exit_code"),
            )
            result["parsed"] = parsed
            status = "PASSED" if parsed["passed"] else "FAILED"
            io_rate = parsed.get("io_rate") or "N/A"
            print(f"  [{status}] {result['server']} - io_rate={io_rate} MB/s")
            self._log(
                "info" if parsed["passed"] else "error",
                f"Disk_Test {result['server']}: {status}, io_rate={io_rate} MB/s",
            )

        self.collector.add_batch_results(results)
        return results

    def generate_final_report(self):
        print("\n" + "=" * 60)
        print("STEP 5: Generating Final Report")
        print("=" * 60)
        self._log("info", "STEP 5: Generating Final Report")

        summary = self.collector.get_summary()

        print("\nSUMMARY REPORT")
        print(f"  Total tests executed: {summary['total_tests']}")
        print(f"  Passed: {summary['passed']} | Failed: {summary['failed']}")
        print(f"  Pass Rate: {summary['pass_rate']:.2f}%")
        print(f"  Total duration: {summary['duration_seconds']:.2f} seconds")
        self._log(
            "info",
            (
                "Summary: "
                f"total={summary['total_tests']}, passed={summary['passed']}, "
                f"failed={summary['failed']}, pass_rate={summary['pass_rate']:.2f}%"
            ),
        )

        print("\nPer-server statistics:")
        for server, stats in summary["server_stats"].items():
            print(
                f"  {server}: {stats['passed']} passed, "
                f"{stats['failed']} failed, {stats['total_time']:.2f}s total"
            )

        failures = self.collector.find_failures()
        if failures:
            print(f"\nFAILURES DETECTED ({len(failures)} tests failed):")
            for failure in failures:
                parsed = failure.get("parsed") or {}
                error_msg = parsed.get("error_message") or failure.get("stderr") or "No error message"
                print(f"  - {failure['server']} - {failure['test_name']}: {error_msg[:160]}")
                self._log("error", f"{failure['server']} - {failure['test_name']}: {error_msg[:300]}")
        else:
            print("\nALL TESTS PASSED.")
            self._log("info", "All tests passed")

        self.collector.export_json(f"reports/report_{self.run_id}.json")
        self.collector.export_csv(f"reports/report_{self.run_id}.csv")

        return summary

    def run_full_test_suite(self):
        print("\n" + "=" * 60)
        print("SERVER STABILITY TEST SYSTEM")
        print("=" * 60)
        self._log("info", "Server Stability Test System started")

        try:
            print("\n[RUN] Connecting to all servers...")
            self._log("info", "Connecting to all servers")
            self.ssh_manager.connect_all()

            if not self.ssh_manager.connections:
                print("[FAIL] No servers connected. Aborting.")
                print(
                    "[HINT] If the Docker containers are running, start SSH inside them:\n"
                    '       for ($i = 1; $i -le 5; $i++) { docker exec "test-server-$i" '
                    'bash -lc "mkdir -p /var/run/sshd && /usr/sbin/sshd" }'
                )
                self._log("error", "No servers connected. Aborting")
                return None

            self.run_pre_checks()

            if self.test_config["cpu"]["enabled"]:
                self.run_cpu_test()

            if self.test_config["ram"]["enabled"]:
                self.run_ram_test()

            if self.test_config["disk"]["enabled"]:
                self.run_disk_test()

            summary = self.generate_final_report()
            print("\n[OK] Test execution completed.")
            self._log("info", "Test execution completed")
            return summary
        finally:
            self.ssh_manager.disconnect_all()
            self._log("info", "Disconnected from all servers")


if __name__ == "__main__":
    app_logger = setup_logger()
    print(f"[INFO] Log file: {app_logger.log_file}")
    tester = ServerStabilityTester(SERVERS, get_test_config(), logger=app_logger)
    tester.run_full_test_suite()
