from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
import random
import uuid

import pandas as pd

from profiles import REPORT_COLUMNS, SOURCE_ORDER, SOURCE_PROFILES, SourceProfile


@dataclass(frozen=True)
class Employee:
    employee_id: str
    employee_name: str


@dataclass
class GenerationSummary:
    employees_count: int
    report_count: int
    files_created: int
    formats: tuple[str, ...]
    output_dir: Path
    generated_files: list[Path]
    errors: list[str]


def generate_employees(count: int) -> list[Employee]:
    """Создает список сотрудников в предсказуемом формате."""

    last_names = (
        "Иванов",
        "Петров",
        "Сидоров",
        "Смирнов",
        "Кузнецов",
        "Попов",
        "Васильев",
        "Новиков",
        "Федоров",
        "Морозов",
    )
    initials = ("И.И.", "П.П.", "С.С.", "А.В.", "Д.М.", "Е.К.", "Н.О.", "Р.Т.", "Ю.Л.", "В.Г.")

    employees: list[Employee] = []
    for index in range(count):
        employee_id = f"employee_{index + 1:03d}"
        employee_name = f"{last_names[index % len(last_names)]} {initials[index % len(initials)]}"
        employees.append(Employee(employee_id=employee_id, employee_name=employee_name))
    return employees


def generate_report_rows(
    employee: Employee,
    report_date: date,
    source: str,
    min_rows: int,
    max_rows: int,
    rng: random.Random | None = None,
) -> list[dict[str, object]]:
    """Формирует строки одного отчета для выбранного источника."""

    profile = SOURCE_PROFILES[source]
    rng = rng or random.Random()
    row_count = _pick_row_count(profile, min_rows, max_rows, rng)

    rows: list[dict[str, object]] = []
    known_operation_ids: list[str] = []

    # Для "грязного" источника используем накопленные operation_id,
    # чтобы иногда специально возвращать дубли.
    for _ in range(row_count):
        operation_id = _build_operation_id(known_operation_ids, profile, rng)
        known_operation_ids.append(operation_id)

        row = {
            "date": report_date.isoformat(),
            "employee_id": employee.employee_id,
            "employee_name": employee.employee_name,
            "source": source,
            "operation_id": operation_id,
            "operation_type": _pick_operation_type(profile, rng),
            "service_time_sec": _pick_service_time(profile, rng),
            "processing_time_sec": _pick_processing_time(profile, rng),
        }
        rows.append(row)

    return rows


def generate_single_report(
    employee: Employee,
    report_date: date,
    source: str,
    min_rows: int,
    max_rows: int,
    output_dir: Path,
    formats: tuple[str, ...],
    rng: random.Random | None = None,
) -> list[Path]:
    """Генерирует один отчет и сохраняет его в выбранных форматах."""

    rows = generate_report_rows(
        employee=employee,
        report_date=report_date,
        source=source,
        min_rows=min_rows,
        max_rows=max_rows,
        rng=rng,
    )
    dataframe = pd.DataFrame(rows, columns=REPORT_COLUMNS)
    dataframe = dataframe.astype(
        {
            "service_time_sec": "Int64",
            "processing_time_sec": "Int64",
        }
    )

    base_name = f"{report_date.isoformat()}_{employee.employee_id}_{source}"
    created_files: list[Path] = []

    # Один и тот же набор строк может быть выгружен в несколько форматов за один проход.
    for output_format in formats:
        file_path = output_dir / f"{base_name}.{output_format}"
        _save_dataframe(dataframe, file_path, output_format)
        created_files.append(file_path)

    return created_files


def generate_all_reports(
    employee_count: int,
    report_date: date,
    min_rows: int,
    max_rows: int,
    output_dir: Path,
    formats: tuple[str, ...],
    seed: int | None = None,
) -> GenerationSummary:
    """Генерирует полный комплект отчетов по всем сотрудникам и источникам."""

    rng = random.Random(seed)
    output_dir.mkdir(parents=True, exist_ok=True)

    employees = generate_employees(employee_count)
    generated_files: list[Path] = []
    errors: list[str] = []

    for employee in employees:
        for source in SOURCE_ORDER:
            try:
                created_files = generate_single_report(
                    employee=employee,
                    report_date=report_date,
                    source=source,
                    min_rows=min_rows,
                    max_rows=max_rows,
                    output_dir=output_dir,
                    formats=formats,
                    rng=rng,
                )
                generated_files.extend(created_files)
            except Exception as error:  # pragma: no cover - логирование для GUI
                errors.append(f"{employee.employee_id} / {source}: {error}")

    return GenerationSummary(
        employees_count=employee_count,
        report_count=employee_count * len(SOURCE_ORDER),
        files_created=len(generated_files),
        formats=formats,
        output_dir=output_dir,
        generated_files=generated_files,
        errors=errors,
    )


def _pick_row_count(profile: SourceProfile, min_rows: int, max_rows: int, rng: random.Random) -> int:
    if min_rows == max_rows:
        return min_rows

    span = max_rows - min_rows
    min_share, max_share = profile.row_share_range
    lower_bound = min_rows + int(span * min_share)
    upper_bound = min_rows + int(span * max_share)

    lower_bound = max(min_rows, min(lower_bound, max_rows))
    upper_bound = max(lower_bound, min(upper_bound, max_rows))
    return rng.randint(lower_bound, upper_bound)


def _pick_operation_type(profile: SourceProfile, rng: random.Random) -> str:
    dirty = profile.dirty
    if dirty.operation_type_variants and rng.random() < dirty.operation_type_variant_ratio:
        return rng.choice(dirty.operation_type_variants)
    return rng.choice(profile.operation_types)


def _pick_service_time(profile: SourceProfile, rng: random.Random) -> int:
    dirty = profile.dirty
    if dirty.service_time_outlier_range and rng.random() < dirty.outlier_service_ratio:
        return rng.randint(*dirty.service_time_outlier_range)
    return rng.randint(*profile.service_time_range)


def _pick_processing_time(profile: SourceProfile, rng: random.Random) -> int | None:
    dirty = profile.dirty
    if dirty.missing_processing_ratio > 0 and rng.random() < dirty.missing_processing_ratio:
        return None
    if dirty.processing_time_outlier_range and rng.random() < dirty.outlier_processing_ratio:
        return rng.randint(*dirty.processing_time_outlier_range)
    return rng.randint(*profile.processing_time_range)


def _build_operation_id(
    known_operation_ids: list[str],
    profile: SourceProfile,
    rng: random.Random,
) -> str:
    dirty = profile.dirty
    if known_operation_ids and dirty.duplicate_operation_ratio > 0 and rng.random() < dirty.duplicate_operation_ratio:
        return rng.choice(known_operation_ids)
    return f"op_{uuid.uuid4().hex[:12]}"


def _save_dataframe(dataframe: pd.DataFrame, file_path: Path, output_format: str) -> None:
    if output_format == "csv":
        dataframe.to_csv(file_path, index=False, encoding="utf-8-sig")
        return
    if output_format == "xlsx":
        dataframe.to_excel(file_path, index=False)
        return
    raise ValueError(f"Неподдерживаемый формат: {output_format}")
