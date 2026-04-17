from __future__ import annotations

from pathlib import Path

from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.worksheet import Worksheet
import pandas as pd

from domain import DailyProcessingResult


HEADER_FILL = PatternFill("solid", fgColor="D9E7F5")
HEADER_FONT = Font(bold=True)
THIN_SIDE = Side(style="thin", color="D6DCE5")
THICK_SIDE = Side(style="thick", color="8FA9C4")
ROW_FILLS = (
    PatternFill("solid", fgColor="ECF4FB"),
    PatternFill("solid", fgColor="EEF7EA"),
)


def export_daily_summary(result: DailyProcessingResult, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        result.summary_df.to_excel(writer, sheet_name="Сводка", index=False)

        workbook = writer.book
        summary_sheet = writer.sheets["Сводка"]
        log_sheet = workbook.create_sheet("Лог обработки")
        methodology_sheet = workbook.create_sheet("Методика")

        format_summary_sheet(summary_sheet, row_count=len(result.summary_df))
        write_log_sheet(log_sheet, result)
        write_methodology_sheet(methodology_sheet)


def format_summary_sheet(sheet: Worksheet, *, row_count: int) -> None:
    max_row = max(1, row_count + 1)
    max_col = sheet.max_column

    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{sheet.cell(row=max_row, column=max_col).coordinate}"

    for cell in sheet[1]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = Border(top=THIN_SIDE, right=THIN_SIDE, bottom=THIN_SIDE, left=THIN_SIDE)

    apply_employee_group_styles(sheet, row_count=row_count)
    apply_numeric_formats(sheet, row_count=row_count)
    apply_speed_index_color_scale(sheet, row_count=row_count)
    autosize_columns(sheet)


def apply_employee_group_styles(sheet: Worksheet, *, row_count: int) -> None:
    if row_count <= 0:
        return

    last_col = sheet.max_column
    current_employee = None
    fill_index = -1
    group_start_row = 2

    for row_idx in range(2, row_count + 2):
        employee_value = sheet.cell(row=row_idx, column=1).value
        employee_changed = employee_value != current_employee
        if employee_changed:
            if row_idx > 2:
                apply_group_bottom_border(sheet, start_row=group_start_row, end_row=row_idx - 1, last_col=last_col)
            fill_index += 1
            group_start_row = row_idx
        current_fill = ROW_FILLS[fill_index % len(ROW_FILLS)]

        for col_idx in range(1, last_col + 1):
            cell = sheet.cell(row=row_idx, column=col_idx)
            cell.fill = current_fill
            cell.alignment = Alignment(vertical="center")
            cell.border = Border(top=THIN_SIDE, right=THIN_SIDE, bottom=THIN_SIDE, left=THIN_SIDE)
            if employee_changed and row_idx > 2:
                cell.border = Border(top=THICK_SIDE, right=THIN_SIDE, bottom=THIN_SIDE, left=THIN_SIDE)
                if col_idx == 1:
                    cell.font = Font(bold=True)
        current_employee = employee_value

    apply_group_bottom_border(sheet, start_row=group_start_row, end_row=row_count + 1, last_col=last_col)


def apply_group_bottom_border(sheet: Worksheet, *, start_row: int, end_row: int, last_col: int) -> None:
    for col_idx in range(1, last_col + 1):
        cell = sheet.cell(row=end_row, column=col_idx)
        cell.border = Border(
            top=cell.border.top,
            right=cell.border.right,
            bottom=THICK_SIDE,
            left=cell.border.left,
        )
    sheet.cell(row=start_row, column=1).font = Font(bold=True)


def apply_numeric_formats(sheet: Worksheet, *, row_count: int) -> None:
    for row_idx in range(2, row_count + 2):
        sheet.cell(row=row_idx, column=3).number_format = "0"
        for col_idx in (4, 5, 6, 8):
            sheet.cell(row=row_idx, column=col_idx).number_format = "0.00"


def apply_speed_index_color_scale(sheet: Worksheet, *, row_count: int) -> None:
    if row_count <= 0:
        return

    rule = ColorScaleRule(
        start_type="num",
        start_value=0,
        start_color="F8D7DA",
        mid_type="num",
        mid_value=50,
        mid_color="FFF3CD",
        end_type="num",
        end_value=100,
        end_color="D4EDDA",
    )
    sheet.conditional_formatting.add(f"H2:H{row_count + 1}", rule)


def write_log_sheet(sheet: Worksheet, result: DailyProcessingResult) -> None:
    metrics = [
        ("Дата сводки", result.log.summary_date),
        ("Входных файлов найдено", result.log.input_file_count),
        ("Файлов успешно прочитано", result.log.read_file_count),
        ("Строк до очистки", result.log.rows_before_cleanup),
        ("Строк после очистки", result.log.rows_after_cleanup),
        ("Дублей удалено", result.log.duplicates_removed),
        ("Строк отброшено как невалидные", result.log.invalid_rows_removed),
    ]

    for row_idx, (title, value) in enumerate(metrics, start=1):
        title_cell = sheet.cell(row=row_idx, column=1, value=title)
        value_cell = sheet.cell(row=row_idx, column=2, value=value)
        title_cell.font = HEADER_FONT
        title_cell.fill = HEADER_FILL
        title_cell.border = Border(top=THIN_SIDE, right=THIN_SIDE, bottom=THIN_SIDE, left=THIN_SIDE)
        value_cell.border = Border(top=THIN_SIDE, right=THIN_SIDE, bottom=THIN_SIDE, left=THIN_SIDE)

    current_row = len(metrics) + 2
    current_row = write_text_block(sheet, current_row, "Обработанные файлы", result.log.processed_files)

    if result.log.read_errors:
        current_row += 1
        current_row = write_text_block(sheet, current_row, "Ошибки чтения", result.log.read_errors)

    if result.log.warnings:
        current_row += 1
        write_text_block(sheet, current_row, "Предупреждения", result.log.warnings)

    autosize_columns(sheet)


def write_methodology_sheet(sheet: Worksheet) -> None:
    rows = [
        (
            "Расчет total_time_sec",
            "total_time_sec = service_time_sec + processing_time_sec; пустой processing_time_sec считается 0.",
        ),
        (
            "Нормализация операций",
            "Тип операции приводится к нижнему регистру, символ '_' заменяется на пробел, лишние пробелы схлопываются, затем применяется словарь канонизации.",
        ),
        (
            "Дедупликация",
            "Если есть operation_id, дубликат определяется по date + employee_id + source + operation_id; иначе по date + employee_id + source + operation_type + service_time_sec + processing_time_sec.",
        ),
        (
            "Индекс скорости",
            "Для каждой операции внутри одной дневной сводки самый быстрый сотрудник по среднему времени получает 100, самый медленный получает 0, остальные значения рассчитываются линейно между ними.",
        ),
        (
            "Категория",
            "A: score >= 67; B: 34 <= score < 67; C: score < 34.",
        ),
    ]

    for row_idx, (title, text) in enumerate(rows, start=1):
        title_cell = sheet.cell(row=row_idx, column=1, value=title)
        text_cell = sheet.cell(row=row_idx, column=2, value=text)
        title_cell.font = HEADER_FONT
        title_cell.fill = HEADER_FILL
        title_cell.alignment = Alignment(vertical="top")
        text_cell.alignment = Alignment(wrap_text=True, vertical="top")

    autosize_columns(sheet)
    sheet.column_dimensions["B"].width = max(sheet.column_dimensions["B"].width or 0, 90)


def write_text_block(sheet: Worksheet, start_row: int, title: str, values: list[str]) -> int:
    title_cell = sheet.cell(row=start_row, column=1, value=title)
    title_cell.font = HEADER_FONT
    title_cell.fill = HEADER_FILL
    title_cell.border = Border(top=THIN_SIDE, right=THIN_SIDE, bottom=THIN_SIDE, left=THIN_SIDE)

    if not values:
        cell = sheet.cell(row=start_row + 1, column=1, value="Нет")
        cell.border = Border(top=THIN_SIDE, right=THIN_SIDE, bottom=THIN_SIDE, left=THIN_SIDE)
        return start_row + 1

    current_row = start_row
    for value in values:
        current_row += 1
        cell = sheet.cell(row=current_row, column=1, value=value)
        cell.border = Border(top=THIN_SIDE, right=THIN_SIDE, bottom=THIN_SIDE, left=THIN_SIDE)
        cell.alignment = Alignment(wrap_text=True)

    return current_row


def autosize_columns(sheet: Worksheet) -> None:
    for column_cells in sheet.columns:
        max_length = 0
        column_letter = column_cells[0].column_letter
        for cell in column_cells:
            if cell.value is None:
                continue
            max_length = max(max_length, len(str(cell.value)))
        sheet.column_dimensions[column_letter].width = min(max(max_length + 2, 12), 90)
