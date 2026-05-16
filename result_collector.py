import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List


class ResultCollector:
    """Collect test results and export summary reports."""

    def __init__(self, run_id: str | None = None):
        self.results = []
        self.start_time = datetime.now()
        self.run_id = run_id or self.start_time.strftime("%Y%m%d_%H%M%S")

    def add_result(self, result: Dict):
        result.setdefault("run_id", self.run_id)
        self.results.append(result)

    def add_batch_results(self, results: List[Dict]):
        for result in results:
            result.setdefault("run_id", self.run_id)
        self.results.extend(results)

    @staticmethod
    def _result_passed(result: Dict) -> bool:
        parsed = result.get("parsed")
        if isinstance(parsed, dict) and "passed" in parsed:
            return bool(parsed["passed"])
        return bool(result.get("success", False))

    def get_summary(self) -> Dict:
        total_tests = len(self.results)
        passed_tests = sum(1 for result in self.results if self._result_passed(result))
        failed_tests = total_tests - passed_tests

        server_stats = {}
        for result in self.results:
            server = result["server"]
            if server not in server_stats:
                server_stats[server] = {"passed": 0, "failed": 0, "total_time": 0.0}

            if self._result_passed(result):
                server_stats[server]["passed"] += 1
            else:
                server_stats[server]["failed"] += 1

            server_stats[server]["total_time"] += result.get("execution_time", 0.0)

        return {
            "run_id": self.run_id,
            "total_tests": total_tests,
            "passed": passed_tests,
            "failed": failed_tests,
            "pass_rate": (passed_tests / total_tests * 100) if total_tests else 0,
            "server_stats": server_stats,
            "duration_seconds": (datetime.now() - self.start_time).total_seconds(),
        }

    def export_json(self, filepath: str):
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("w", encoding="utf-8") as file:
            json.dump(
                {
                    "run_id": self.run_id,
                    "summary": self.get_summary(),
                    "detailed_results": self.results,
                    "timestamp": self.start_time.isoformat(),
                },
                file,
                indent=2,
            )

        print(f"[OK] Exported JSON to {filepath}")

    def export_csv(self, filepath: str):
        if not self.results:
            return

        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)

        fieldnames = sorted({key for result in self.results for key in result.keys()})
        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(self.results)

        print(f"[OK] Exported CSV to {filepath}")

    def find_failures(self) -> List[Dict]:
        return [result for result in self.results if not self._result_passed(result)]
