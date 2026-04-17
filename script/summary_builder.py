from __future__ import annotations

import pandas as pd

from config import CATEGORY_A_THRESHOLD, CATEGORY_B_THRESHOLD, SUMMARY_COLUMNS


"""Построение финальной таблицы эффективности.

Этот модуль содержит бизнес-метрики: группировку, count/min/max/avg и
категории скорости. Он не знает, откуда пришли данные и куда они будут
экспортированы.
"""


def aggregate_summary(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)

    employee_display = frame.apply(build_employee_display, axis=1)
    working = frame.assign(employee_display=employee_display)

    grouped = (
        working.groupby(["employee_id", "employee_display", "operation_type"], dropna=False, as_index=False)
        .agg(
            clients_count=("total_time_sec", "size"),
            min_time_sec=("total_time_sec", "min"),
            max_time_sec=("total_time_sec", "max"),
            avg_time_sec=("total_time_sec", "mean"),
        )
        .sort_values(["employee_display", "operation_type"], kind="stable")
        .reset_index(drop=True)
    )

    # Индекс скорости считается внутри каждого типа операции.
    # Так быстрые и сложные операции не сравниваются одним абсолютным порогом.
    grouped["speed_index"] = grouped.groupby("operation_type", dropna=False)["avg_time_sec"].transform(
        calculate_speed_index_series
    )
    grouped["speed_index"] = grouped["speed_index"].round(2)
    grouped["category"] = grouped["speed_index"].map(resolve_category)

    result = grouped.rename(
        columns={
            "employee_display": "Сотрудник",
            "operation_type": "Тип операции",
            "clients_count": "Кол-во клиентов",
            "min_time_sec": "Мин. время, сек",
            "max_time_sec": "Макс. время, сек",
            "avg_time_sec": "Среднее время, сек",
            "category": "Категория",
            "speed_index": "Индекс скорости",
        }
    )

    result["Кол-во клиентов"] = result["Кол-во клиентов"].astype(int)
    for column in ("Мин. время, сек", "Макс. время, сек", "Среднее время, сек"):
        result[column] = result[column].round(2)

    return result.loc[:, SUMMARY_COLUMNS]


def build_employee_display(row: pd.Series) -> str:
    employee_id = str(row["employee_id"]).strip()
    employee_name = str(row["employee_name"]).strip() if pd.notna(row["employee_name"]) else ""
    if not employee_name or employee_name == employee_id:
        return employee_id
    return f"{employee_name} ({employee_id})"


def calculate_speed_index_series(avg_time_series: pd.Series) -> pd.Series:
    min_avg = avg_time_series.min()
    max_avg = avg_time_series.max()
    if pd.isna(min_avg) or pd.isna(max_avg):
        return pd.Series(0.0, index=avg_time_series.index, dtype="float64")
    if max_avg == min_avg:
        return pd.Series(100.0, index=avg_time_series.index, dtype="float64")
    return ((max_avg - avg_time_series) / (max_avg - min_avg) * 100.0).astype("float64")


def resolve_category(score: float) -> str:
    if score >= CATEGORY_A_THRESHOLD:
        return "A"
    if score >= CATEGORY_B_THRESHOLD:
        return "B"
    return "C"
