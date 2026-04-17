from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd


"""Общие модели pipeline.

Модуль хранит контракты между этапами обработки: поиск файлов, очистка,
агрегация и экспорт работают с одними и теми же структурами данных.
"""


@dataclass(frozen=True)
class ReportFile:
    """Описание входного отчета и метаданных, восстановленных из имени файла."""

    path: Path
    date: str | None
    employee_id: str | None
    source: str | None


@dataclass
class DayProcessingLog:
    """Метрики обработки одной даты для листа `Лог обработки`."""

    summary_date: str
    input_file_count: int
    read_file_count: int
    rows_before_cleanup: int
    rows_after_cleanup: int
    duplicates_removed: int
    invalid_rows_removed: int
    processed_files: list[str]
    warnings: list[str] = field(default_factory=list)
    read_errors: list[str] = field(default_factory=list)


@dataclass
class DailyProcessingResult:
    """Итог обработки одной даты: таблица сводки и технический лог."""

    summary_date: str
    summary_df: pd.DataFrame
    log: DayProcessingLog
