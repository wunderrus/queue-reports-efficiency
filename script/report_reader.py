from __future__ import annotations

from pathlib import Path

import pandas as pd

from config import CSV_ENCODINGS, SUPPORTED_SUFFIXES


"""Чтение табличных отчетов.

Этот слой изолирует работу с форматами файлов от бизнес-логики pipeline.
Остальные модули получают уже готовый pandas.DataFrame и не знают, был ли
источник CSV или Excel.
"""


def read_tabular_file(path: Path, *, nrows: int | None = None) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return read_csv_with_fallback(path, nrows=nrows)
    if suffix in SUPPORTED_SUFFIXES:
        return pd.read_excel(path, nrows=nrows)
    raise ValueError(f"Unsupported file type: {path.suffix}")


def read_csv_with_fallback(path: Path, *, nrows: int | None = None) -> pd.DataFrame:
    """Читает CSV с несколькими кодировками и разделителями.

    Реальные выгрузки часто отличаются кодировкой и разделителем. Fallback
    здесь намеренно находится в reader-слое, чтобы очистка данных не зависела
    от технических вариантов файла.
    """

    last_error: Exception | None = None
    attempts = (
        {"sep": ","},
        {"sep": ";"},
        {"sep": None, "engine": "python"},
    )

    for encoding in CSV_ENCODINGS:
        for read_kwargs in attempts:
            try:
                frame = pd.read_csv(path, encoding=encoding, nrows=nrows, **read_kwargs)
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                continue

            if len(frame.columns) == 1 and read_kwargs["sep"] is not None:
                continue
            return frame

    if last_error is None:
        raise ValueError(f"Unable to read CSV file: {path}")
    raise last_error
