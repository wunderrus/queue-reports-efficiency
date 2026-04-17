from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "script"))

from summary_builder import aggregate_summary  # noqa: E402


class SummaryBuilderTests(unittest.TestCase):
    def test_aggregates_metrics_and_assigns_speed_categories(self) -> None:
        # Для одной операции сотрудники получают разные средние времена:
        # 10 сек -> A, 20 сек -> B, 30 сек -> C.
        frame = pd.DataFrame(
            [
                build_row("employee_001", "Иванов И.И.", 10),
                build_row("employee_001", "Иванов И.И.", 10),
                build_row("employee_002", "Петров П.П.", 20),
                build_row("employee_002", "Петров П.П.", 20),
                build_row("employee_003", "Сидоров С.С.", 30),
                build_row("employee_003", "Сидоров С.С.", 30),
            ]
        )

        summary = aggregate_summary(frame)

        self.assertEqual(len(summary), 3)
        by_employee = {row["Сотрудник"]: row for row in summary.to_dict(orient="records")}

        fast = by_employee["Иванов И.И. (employee_001)"]
        middle = by_employee["Петров П.П. (employee_002)"]
        slow = by_employee["Сидоров С.С. (employee_003)"]

        self.assertEqual(fast["Кол-во клиентов"], 2)
        self.assertEqual(fast["Мин. время, сек"], 10)
        self.assertEqual(fast["Макс. время, сек"], 10)
        self.assertEqual(fast["Среднее время, сек"], 10)
        self.assertEqual(fast["Категория"], "A")
        self.assertEqual(fast["Индекс скорости"], 100)

        self.assertEqual(middle["Категория"], "B")
        self.assertEqual(middle["Индекс скорости"], 50)

        self.assertEqual(slow["Категория"], "C")
        self.assertEqual(slow["Индекс скорости"], 0)


def build_row(employee_id: str, employee_name: str, total_time: int) -> dict[str, object]:
    return {
        "date": "2026-04-17",
        "employee_id": employee_id,
        "employee_name": employee_name,
        "source": "source_1",
        "operation_id": f"op_{employee_id}_{total_time}",
        "operation_type": "Справка",
        "service_time_sec": total_time,
        "processing_time_sec": 0,
        "total_time_sec": total_time,
    }


if __name__ == "__main__":
    unittest.main()
