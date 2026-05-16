import unittest

from test_modules.disk_test import parse_disk_result


class TestDiskTest(unittest.TestCase):
    def test_parse_disk_result_passes_when_stress_ng_completes(self):
        stderr = """stress-ng: info:  [1003] successful run completed in 5.00s
stress-ng: info:  [1003] hdd                256      5.00      0.40      0.20       51.20 mb/sec
"""

        result = parse_disk_result("", stderr, exit_code=0)

        self.assertTrue(result["passed"])
        self.assertEqual(result["method"], "stress-ng")
        self.assertEqual(result["io_rate"], 51.2)
        self.assertIsNone(result["error_message"])

    def test_parse_disk_result_detects_missing_stress_ng(self):
        stderr = "stress-ng is not installed"

        result = parse_disk_result("", stderr, exit_code=127)

        self.assertFalse(result["passed"])
        self.assertEqual(result["error_message"], "stress-ng is not installed")

    def test_parse_disk_result_returns_default_error_when_output_has_no_success_marker(self):
        stderr = "disk command timed out"

        result = parse_disk_result("", stderr, exit_code=1)

        self.assertFalse(result["passed"])
        self.assertEqual(result["error_message"], "disk command timed out")


if __name__ == "__main__":
    unittest.main()
