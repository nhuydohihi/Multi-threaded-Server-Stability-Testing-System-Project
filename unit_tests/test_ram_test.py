import unittest

from test_modules.ram_test import parse_ram_info, parse_ram_result


class TestRamTest(unittest.TestCase):
    def test_parse_ram_result_passes_when_stress_ng_reports_success(self):
        stderr = """stress-ng: info:  [998] successful run completed in 15.01s
stress-ng: info:  [998] stressor       bogo ops real time  usr time  sys time   bogo ops/s     bogo ops/s
stress-ng: info:  [998] vm               633844     15.00      1.00      2.00     42256.26       21128.13
"""

        result = parse_ram_result("", stderr, exit_code=0, memory_mb=512)

        self.assertTrue(result["passed"])
        self.assertEqual(result["memory_allocated_mb"], 512)
        self.assertEqual(result["method"], "stress-ng")
        self.assertEqual(result["bogo_ops"], 633844.0)
        self.assertIsNone(result["error_message"])

    def test_parse_ram_result_fails_when_vm_reports_zero_operations(self):
        stderr = """stress-ng: info:  [1702] successful run completed in 17.79s
stress-ng: info:  [1702] stressor       bogo ops real time  usr time  sys time   bogo ops/s     bogo ops/s
stress-ng: info:  [1702] vm                    0     17.79      0.00     16.09         0.00           0.00
"""

        result = parse_ram_result("", stderr, exit_code=0, memory_mb=5000)

        self.assertFalse(result["passed"])
        self.assertEqual(result["bogo_ops"], 0.0)
        self.assertEqual(result["error_message"], "RAM stressor completed zero operations")

    def test_parse_ram_result_detects_out_of_memory_error(self):
        stderr = "stress-ng: error: [100] out of memory\n"

        result = parse_ram_result("", stderr, exit_code=1, memory_mb=2048)

        self.assertFalse(result["passed"])
        self.assertEqual(result["error_message"], "Out of memory error")

    def test_parse_ram_info_prefers_cgroup_v2_limits(self):
        info_output = """               total        used        free      shared  buff/cache   available
Mem:           15848        1128       13222          10        1498       14722
Swap:              0           0           0
__CGROUP_LIMITS__
MEMORY_MAX=1073741824
MEMORY_CURRENT=20971520
SWAP_MAX=1073741824
SWAP_CURRENT=1048576
"""

        result = parse_ram_info(info_output)

        self.assertEqual(result["source"], "cgroup")
        self.assertEqual(result["total_mb"], 1024)
        self.assertEqual(result["used_mb"], 20)
        self.assertEqual(result["available_mb"], 1004)
        self.assertEqual(result["swap_total_mb"], 1024)
        self.assertEqual(result["swap_used_mb"], 1)
        self.assertEqual(result["swap_free_mb"], 1023)


if __name__ == "__main__":
    unittest.main()
