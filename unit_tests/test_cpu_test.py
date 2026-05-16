import unittest

from test_modules.cpu_test import parse_cpu_result


class TestCpuTest(unittest.TestCase):
    def test_parse_cpu_result_passes_for_stress_ng_output(self):
        stderr = """stress-ng: info:  [1683] successful run completed in 13.20s
stress-ng: info:  [1683] cpu               33484     13.17     45.80      0.12      2543.14         729.18 bogo ops/s
"""

        result = parse_cpu_result("", stderr, exit_code=0)

        self.assertTrue(result["passed"])
        self.assertEqual(result["method"], "stress-ng")
        self.assertEqual(result["bogo_ops"], 729.18)
        self.assertIsNone(result["error_message"])

    def test_parse_cpu_result_passes_for_fallback_output(self):
        stdout = """fallback cpu test completed
workers: 8
"""

        result = parse_cpu_result(stdout, "", exit_code=0)

        self.assertTrue(result["passed"])
        self.assertEqual(result["method"], "fallback-yes")
        self.assertEqual(result["workers"], 8)
        self.assertIsNone(result["error_message"])

    def test_parse_cpu_result_fails_when_command_errors(self):
        stderr = "stress-ng: command not found"

        result = parse_cpu_result("", stderr, exit_code=127)

        self.assertFalse(result["passed"])
        self.assertEqual(result["exit_code"], 127)
        self.assertEqual(result["error_message"], "stress-ng: command not found")


if __name__ == "__main__":
    unittest.main()
