from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "script"))

from report_deduplicator import deduplicate_rows  # noqa: E402


class ReportDeduplicatorTests(unittest.TestCase):
    def test_deduplicates_rows_with_and_without_operation_id(self) -> None:
        # Проверяем обе стратегии: по operation_id и по содержимому строки.
        frame = pd.DataFrame(
            [
                build_row(row_order=0, operation_id="op_1", has_operation_id=True),
                build_row(row_order=1, operation_id="op_1", has_operation_id=True),
                build_row(row_order=2, operation_id=pd.NA, has_operation_id=False),
                build_row(row_order=3, operation_id=pd.NA, has_operation_id=False),
            ]
        )

        deduplicated, duplicates_removed = deduplicate_rows(frame)

        self.assertEqual(duplicates_removed, 2)
        self.assertEqual(len(deduplicated), 2)
        self.assertNotIn("_has_operation_id", deduplicated.columns)
        self.assertNotIn("_row_order", deduplicated.columns)
        self.assertNotIn("_source_file", deduplicated.columns)
        self.assertTrue(deduplicated["operation_id"].notna().all())


def build_row(*, row_order: int, operation_id: object, has_operation_id: bool) -> dict[str, object]:
    return {
        "date": "2026-04-17",
        "employee_id": "employee_001",
        "employee_name": "Иванов И.И.",
        "source": "source_1",
        "operation_id": operation_id,
        "operation_type": "Справка",
        "service_time_sec": 10,
        "processing_time_sec": 5,
        "total_time_sec": 15,
        "_has_operation_id": has_operation_id,
        "_source_file": "2026-04-17_employee_001_source_1.csv",
        "_row_order": row_order,
    }


if __name__ == "__main__":
    unittest.main()
