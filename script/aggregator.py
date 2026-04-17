from __future__ import annotations

from pathlib import Path
import logging

import pandas as pd

from config import SUMMARY_COLUMNS
from domain import DailyProcessingResult, DayProcessingLog, ReportFile
from report_cleaner import clean_report_frame
from report_deduplicator import deduplicate_rows
from report_discovery import discover_report_files, group_report_files_by_date
from report_reader import read_tabular_file
from summary_builder import aggregate_summary


"""Координатор pipeline агрегации отчетов.

Файл связывает независимые этапы обработки:
discover -> group -> read -> clean -> deduplicate -> aggregate.
Бизнес-детали этапов находятся в отдельных модулях, чтобы их можно было
тестировать и менять независимо.
"""


logger = logging.getLogger(__name__)


def process_reports(input_dir: Path) -> list[DailyProcessingResult]:
    report_files = discover_report_files(input_dir)
    grouped_files = group_report_files_by_date(report_files)

    results: list[DailyProcessingResult] = []
    for summary_date, files_for_date in grouped_files.items():
        results.append(process_single_date(summary_date, files_for_date))

    return results


def process_single_date(summary_date: str, report_files: list[ReportFile]) -> DailyProcessingResult:
    logger.info("Processing %s (%s files)", summary_date, len(report_files))

    frames: list[pd.DataFrame] = []
    warnings: list[str] = []
    read_errors: list[str] = []
    processed_files: list[str] = []
    rows_before_cleanup = 0
    invalid_rows_removed = 0
    read_file_count = 0

    for report_file in report_files:
        try:
            raw_frame = read_tabular_file(report_file.path)
        except Exception as exc:  # noqa: BLE001
            message = f"{report_file.path.name}: ошибка чтения ({exc})"
            logger.warning(message)
            read_errors.append(message)
            continue

        read_file_count += 1
        processed_files.append(report_file.path.name)
        rows_before_cleanup += len(raw_frame)

        cleaned_frame, file_invalid_rows, file_warnings = clean_report_frame(raw_frame, report_file)
        invalid_rows_removed += file_invalid_rows
        warnings.extend(file_warnings)

        if cleaned_frame.empty:
            continue

        # Отчет может содержать строки другой даты. Они не должны попадать
        # в дневную сводку, даже если файл был сгруппирован по имени.
        foreign_dates_mask = cleaned_frame["date"] != summary_date
        if foreign_dates_mask.any():
            foreign_dates = sorted(cleaned_frame.loc[foreign_dates_mask, "date"].dropna().unique())
            warnings.append(
                f"{report_file.path.name}: обнаружены строки с датами вне сводки {summary_date} "
                f"({', '.join(foreign_dates)}), они пропущены."
            )
            cleaned_frame = cleaned_frame.loc[~foreign_dates_mask].copy()

        if not cleaned_frame.empty:
            frames.append(cleaned_frame)

    if frames:
        combined_frame = pd.concat(frames, ignore_index=True)
        combined_frame, duplicates_removed = deduplicate_rows(combined_frame)
        summary_df = aggregate_summary(combined_frame)
        rows_after_cleanup = len(combined_frame)
    else:
        duplicates_removed = 0
        rows_after_cleanup = 0
        summary_df = pd.DataFrame(columns=SUMMARY_COLUMNS)

    log = DayProcessingLog(
        summary_date=summary_date,
        input_file_count=len(report_files),
        read_file_count=read_file_count,
        rows_before_cleanup=rows_before_cleanup,
        rows_after_cleanup=rows_after_cleanup,
        duplicates_removed=duplicates_removed,
        invalid_rows_removed=invalid_rows_removed,
        processed_files=processed_files,
        warnings=warnings,
        read_errors=read_errors,
    )
    logger.info(
        "Finished %s: %s cleaned rows, %s duplicates removed, %s invalid rows removed.",
        summary_date,
        rows_after_cleanup,
        duplicates_removed,
        invalid_rows_removed,
    )
    return DailyProcessingResult(summary_date=summary_date, summary_df=summary_df, log=log)
