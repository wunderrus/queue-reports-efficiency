from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from pathlib import Path
import logging
import re

import pandas as pd

from config import SUPPORTED_SUFFIXES
from domain import ReportFile
from report_reader import read_tabular_file


"""Поиск и группировка входных отчетов.

Модуль отвечает только за обнаружение файлов и восстановление метаданных из
имени файла или тела отчета. Он не чистит строки и не считает агрегаты.
"""


logger = logging.getLogger(__name__)

FILENAME_PATTERN = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})_(?P<employee_id>employee_[^_]+)_(?P<source>source_[^_]+)$",
    flags=re.IGNORECASE,
)


def discover_report_files(input_dir: Path) -> list[ReportFile]:
    if not input_dir.exists():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")

    files = [
        path
        for path in sorted(input_dir.iterdir())
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES
    ]
    logger.info("Found %s supported report files in %s", len(files), input_dir)
    return [parse_report_file(path) for path in files]


def parse_report_file(path: Path) -> ReportFile:
    match = FILENAME_PATTERN.match(path.stem)
    if not match:
        return ReportFile(path=path, date=None, employee_id=None, source=None)

    return ReportFile(
        path=path,
        date=match.group("date"),
        employee_id=match.group("employee_id"),
        source=match.group("source"),
    )


def group_report_files_by_date(report_files: list[ReportFile]) -> dict[str, list[ReportFile]]:
    grouped: dict[str, list[ReportFile]] = defaultdict(list)

    for report_file in report_files:
        group_date = report_file.date or peek_report_date(report_file.path)
        if not group_date:
            logger.warning(
                "Skipping %s: could not determine report date from file name or file body.",
                report_file.path.name,
            )
            continue

        grouped[group_date].append(replace(report_file, date=group_date))

    return dict(sorted(grouped.items()))


def peek_report_date(path: Path) -> str | None:
    """Пытается определить дату из первых строк файла, если имя нестандартное."""

    try:
        preview = read_tabular_file(path, nrows=5)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to inspect %s for date detection: %s", path.name, exc)
        return None

    if "date" not in preview.columns:
        return None

    parsed_dates = pd.to_datetime(preview["date"], errors="coerce")
    valid_dates = parsed_dates.dropna()
    if valid_dates.empty:
        return None

    return valid_dates.iloc[0].strftime("%Y-%m-%d")
