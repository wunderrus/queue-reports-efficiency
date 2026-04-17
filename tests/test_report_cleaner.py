from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "script"))

from domain import ReportFile  # noqa: E402
from report_cleaner import canonicalize_operation_type, clean_report_frame  # noqa: E402


class ReportCleanerTests(unittest.TestCase):
    def test_operation_type_normalization(self) -> None:
        # Разные варианты написания должны попадать в одну бизнес-категорию.
        self.assertEqual(canonicalize_operation_type("Выдача_карты"), "Выдача карты")
        self.assertEqual(canonicalize_operation_type("  выдача   карты "), "Выдача карты")
        self.assertEqual(canonicalize_operation_type(None), "Неизвестная операция")

    def test_clean_report_frame_fills_missing_processing_time_and_removes_invalid_rows(self) -> None:
        frame = pd.DataFrame(
            [
                {
                    "date": "2026-04-17",
                    "employee_id": "employee_001",
                    "employee_name": "",
                    "source": "source_1",
                    "operation_id": "op_1",
                    "operation_type": "Выдача_карты",
                    "service_time_sec": "10",
                    "processing_time_sec": "",
                },
                {
                    "date": "2026-04-17",
                    "employee_id": "employee_001",
                    "employee_name": "Иванов И.И.",
                    "source": "source_1",
                    "operation_id": "op_2",
                    "operation_type": "Справка",
                    "service_time_sec": "",
                    "processing_time_sec": "",
                },
            ]
        )
        report_file = ReportFile(
            path=Path("2026-04-17_employee_001_source_1.csv"),
            date="2026-04-17",
            employee_id="employee_001",
            source="source_1",
        )

        cleaned, invalid_rows, warnings = clean_report_frame(frame, report_file)

        self.assertEqual(invalid_rows, 1)
        self.assertEqual(len(cleaned), 1)
        self.assertEqual(cleaned.iloc[0]["employee_name"], "employee_001")
        self.assertEqual(cleaned.iloc[0]["operation_type"], "Выдача карты")
        self.assertEqual(cleaned.iloc[0]["processing_time_sec"], 0)
        self.assertEqual(cleaned.iloc[0]["total_time_sec"], 10)
        self.assertEqual(warnings, [])


if __name__ == "__main__":
    unittest.main()
