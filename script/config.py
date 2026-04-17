from __future__ import annotations

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
INPUT_DIR = PROJECT_ROOT / "reports_for_test"
OUTPUT_DIR = PROJECT_ROOT / "summary_output"

EXPECTED_COLUMNS: tuple[str, ...] = (
    "date",
    "employee_id",
    "employee_name",
    "source",
    "operation_id",
    "operation_type",
    "service_time_sec",
    "processing_time_sec",
)

SUMMARY_COLUMNS: tuple[str, ...] = (
    "Сотрудник",
    "Тип операции",
    "Кол-во клиентов",
    "Мин. время, сек",
    "Макс. время, сек",
    "Среднее время, сек",
    "Категория",
    "Индекс скорости",
)

CSV_ENCODINGS: tuple[str, ...] = ("utf-8-sig", "utf-8", "cp1251")
EXCEL_SUFFIXES: frozenset[str] = frozenset({".xlsx", ".xlsm", ".xltx", ".xltm", ".xls"})
SUPPORTED_SUFFIXES: frozenset[str] = frozenset({".csv", *EXCEL_SUFFIXES})

UNKNOWN_OPERATION_LABEL = "Неизвестная операция"
CATEGORY_A_THRESHOLD = 67.0
CATEGORY_B_THRESHOLD = 34.0

OPERATION_NORMALIZATION_MAP: dict[str, str] = {
    "выдача талона": "Выдача талона",
    "справка": "Справка",
    "выдача карты": "Выдача карты",
    "открытие счета": "Открытие счета",
    "платеж": "Платеж",
    "переоформление": "Переоформление",
    "идентификация": "Идентификация",
    "договор": "Договор",
    "проблемный клиент": "Проблемный клиент",
    "неизвестная операция": UNKNOWN_OPERATION_LABEL,
}
