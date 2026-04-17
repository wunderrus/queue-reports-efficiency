from __future__ import annotations

from pathlib import Path
import re

import pandas as pd

from config import EXPECTED_COLUMNS, OPERATION_NORMALIZATION_MAP, UNKNOWN_OPERATION_LABEL
from domain import ReportFile


"""Очистка и нормализация строк отчета.

На вход поступает DataFrame из reader-слоя. На выходе каждая строка имеет
единый набор колонок и технические поля, необходимые для последующей
дедупликации.
"""


def clean_report_frame(frame: pd.DataFrame, report_file: ReportFile) -> tuple[pd.DataFrame, int, list[str]]:
    working = frame.copy()
    working.columns = [str(column).strip() for column in working.columns]
    working["_source_file"] = report_file.path.name
    working["_row_order"] = range(len(working))

    warnings: list[str] = []

    for column in EXPECTED_COLUMNS:
        if column not in working.columns:
            working[column] = pd.NA
            warnings.append(f"{report_file.path.name}: отсутствовала колонка {column}, создана автоматически.")

    fill_missing_with_scalar(working, "date", report_file.date)
    parsed_dates = pd.to_datetime(working["date"], errors="coerce")
    date_invalid_mask = parsed_dates.isna()
    if date_invalid_mask.any():
        warnings.append(
            f"{report_file.path.name}: у {int(date_invalid_mask.sum())} строк не удалось определить дату."
        )
    working["date"] = parsed_dates.dt.strftime("%Y-%m-%d")

    employee_fallback = report_file.employee_id or f"unknown_employee__{report_file.path.stem}"
    source_fallback = report_file.source or f"unknown_source__{report_file.path.stem}"
    fill_missing_with_scalar(working, "employee_id", employee_fallback)
    fill_missing_with_scalar(working, "source", source_fallback)

    working["employee_id"] = clean_text_series(working["employee_id"])
    working["source"] = clean_text_series(working["source"])

    fill_missing_with_scalar(working, "employee_name", None)
    working["employee_name"] = clean_text_series(working["employee_name"])
    missing_employee_name = working["employee_name"].isna() | working["employee_name"].eq("")
    working.loc[missing_employee_name, "employee_name"] = working.loc[missing_employee_name, "employee_id"]

    operation_id_text = clean_text_series(working["operation_id"])
    has_operation_id = operation_id_text.notna() & operation_id_text.ne("")
    working["_has_operation_id"] = has_operation_id
    working["operation_id"] = operation_id_text.where(has_operation_id, pd.NA)

    working["operation_type"] = working["operation_type"].map(canonicalize_operation_type)

    service_numeric, service_messages = coerce_numeric_column(
        working["service_time_sec"],
        column_name="service_time_sec",
        file_name=report_file.path.name,
    )
    processing_numeric, processing_messages = coerce_numeric_column(
        working["processing_time_sec"],
        column_name="processing_time_sec",
        file_name=report_file.path.name,
    )
    warnings.extend(service_messages)
    warnings.extend(processing_messages)

    # Если есть хотя бы одна временная метрика, вторую считаем нулем.
    # Так пустой processing_time_sec не выбрасывает корректную операцию.
    invalid_time_mask = service_numeric.isna() & processing_numeric.isna()
    invalid_rows_mask = date_invalid_mask | invalid_time_mask
    invalid_rows_removed = int(invalid_rows_mask.sum())

    cleaned = working.loc[~invalid_rows_mask].copy()
    if cleaned.empty:
        return cleaned, invalid_rows_removed, warnings

    cleaned["service_time_sec"] = service_numeric.loc[cleaned.index].fillna(0.0)
    cleaned["processing_time_sec"] = processing_numeric.loc[cleaned.index].fillna(0.0)
    cleaned["total_time_sec"] = cleaned["service_time_sec"] + cleaned["processing_time_sec"]

    return cleaned, invalid_rows_removed, warnings


def canonicalize_operation_type(value: object) -> str:
    if pd.isna(value):
        return UNKNOWN_OPERATION_LABEL

    normalized = re.sub(r"\s+", " ", str(value).replace("_", " ").strip().lower())
    if not normalized:
        return UNKNOWN_OPERATION_LABEL

    canonical = OPERATION_NORMALIZATION_MAP.get(normalized)
    if canonical:
        return canonical

    return " ".join(part.capitalize() for part in normalized.split())


def fill_missing_with_scalar(frame: pd.DataFrame, column: str, value: str | None) -> None:
    series = clean_text_series(frame[column])
    frame[column] = series
    if value is None:
        return

    missing_mask = series.isna() | series.eq("")
    frame.loc[missing_mask, column] = value


def clean_text_series(series: pd.Series) -> pd.Series:
    return series.astype("string").str.strip()


def coerce_numeric_column(
    series: pd.Series,
    *,
    column_name: str,
    file_name: str,
) -> tuple[pd.Series, list[str]]:
    text_series = clean_text_series(series)
    numeric_series = pd.to_numeric(text_series, errors="coerce")

    messages: list[str] = []
    invalid_non_empty_mask = text_series.notna() & text_series.ne("") & numeric_series.isna()
    if invalid_non_empty_mask.any():
        messages.append(
            f"{file_name}: в колонке {column_name} найдено {int(invalid_non_empty_mask.sum())} "
            "некорректных нечисловых значений."
        )

    negative_mask = numeric_series < 0
    if negative_mask.any():
        messages.append(
            f"{file_name}: в колонке {column_name} найдено {int(negative_mask.sum())} отрицательных значений."
        )
        numeric_series = numeric_series.mask(negative_mask)

    return numeric_series, messages


def build_technical_operation_id(
    *,
    date_value: str,
    employee_id: str,
    source: str,
    source_file: str,
    row_order: int,
) -> str:
    safe_source_file = re.sub(r"[^0-9A-Za-z_-]+", "-", Path(source_file).stem)
    return f"tech_{date_value}_{employee_id}_{source}_{safe_source_file}_{int(row_order):07d}"
