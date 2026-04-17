from __future__ import annotations

import pandas as pd

from report_cleaner import build_technical_operation_id


"""Дедупликация очищенных строк.

Если источник передал operation_id, он считается главным ключом операции.
Если operation_id нет, используется содержательный ключ строки: дата,
сотрудник, источник, тип операции и времена.
"""


def deduplicate_rows(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    if frame.empty:
        return frame.copy(), 0

    with_operation_id = frame.loc[frame["_has_operation_id"]].copy()
    without_operation_id = frame.loc[~frame["_has_operation_id"]].copy()

    with_operation_id = with_operation_id.drop_duplicates(
        subset=["date", "employee_id", "source", "operation_id"],
        keep="first",
    )
    without_operation_id = without_operation_id.drop_duplicates(
        subset=[
            "date",
            "employee_id",
            "source",
            "operation_type",
            "service_time_sec",
            "processing_time_sec",
        ],
        keep="first",
    )

    deduplicated = (
        pd.concat([with_operation_id, without_operation_id], ignore_index=False)
        .sort_values("_row_order")
        .reset_index(drop=True)
    )
    duplicates_removed = len(frame) - len(deduplicated)

    missing_operation_id = deduplicated["operation_id"].isna()
    if missing_operation_id.any():
        generated_ids = [
            build_technical_operation_id(
                date_value=date_value,
                employee_id=employee_id,
                source=source,
                source_file=source_file,
                row_order=row_order,
            )
            for date_value, employee_id, source, source_file, row_order in deduplicated.loc[
                missing_operation_id,
                ["date", "employee_id", "source", "_source_file", "_row_order"],
            ].itertuples(index=False, name=None)
        ]
        deduplicated.loc[missing_operation_id, "operation_id"] = generated_ids

    deduplicated = deduplicated.drop(columns=["_has_operation_id", "_row_order", "_source_file"])
    return deduplicated, duplicates_removed
