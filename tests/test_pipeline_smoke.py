from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "script"))

from aggregator import process_reports  # noqa: E402


class PipelineSmokeTests(unittest.TestCase):
    def test_process_reports_builds_daily_summary_from_small_csv_set(self) -> None:
        # Smoke-тест проверяет связку этапов без обращения к большим рабочим данным.
        with tempfile.TemporaryDirectory() as temp_dir:
            input_dir = Path(temp_dir)
            write_report(input_dir / "2026-04-17_employee_001_source_1.csv", "employee_001", [10, 20])
            write_report(input_dir / "2026-04-17_employee_002_source_1.csv", "employee_002", [30])

            results = process_reports(input_dir)

        self.assertEqual(len(results), 1)
        result = results[0]
        self.assertEqual(result.summary_date, "2026-04-17")
        self.assertEqual(result.log.read_file_count, 2)
        self.assertEqual(result.log.rows_before_cleanup, 3)
        self.assertEqual(result.log.rows_after_cleanup, 3)
        self.assertEqual(result.log.duplicates_removed, 0)
        self.assertEqual(len(result.summary_df), 2)


def write_report(path: Path, employee_id: str, service_times: list[int]) -> None:
    rows = [
        {
            "date": "2026-04-17",
            "employee_id": employee_id,
            "employee_name": employee_id,
            "source": "source_1",
            "operation_id": f"{employee_id}_{index}",
            "operation_type": "Справка",
            "service_time_sec": service_time,
            "processing_time_sec": 0,
        }
        for index, service_time in enumerate(service_times, start=1)
    ]
    pd.DataFrame(rows).to_csv(path, index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    unittest.main()
