from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from generator import GenerationSummary, generate_all_reports


APP_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUT_DIR = Path("..") / "reports_for_test"


class ReportGeneratorApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Генератор тестовых отчетов")
        self.geometry("760x620")
        self.minsize(700, 560)

        self.employee_count_var = tk.StringVar(value="3")
        self.report_date_var = tk.StringVar(value=date.today().isoformat())
        self.min_rows_var = tk.StringVar(value="10")
        self.max_rows_var = tk.StringVar(value="50")
        self.output_dir_var = tk.StringVar(value=str(DEFAULT_OUTPUT_DIR))
        self.csv_var = tk.BooleanVar(value=True)
        self.xlsx_var = tk.BooleanVar(value=False)

        self._build_layout()

    def _build_layout(self) -> None:
        container = ttk.Frame(self, padding=16)
        container.pack(fill=tk.BOTH, expand=True)

        title = ttk.Label(container, text="Параметры генерации отчетов", font=("Segoe UI", 14, "bold"))
        title.pack(anchor=tk.W, pady=(0, 12))

        form = ttk.Frame(container)
        form.pack(fill=tk.X)
        form.columnconfigure(1, weight=1)

        self._add_labeled_entry(form, 0, "Количество сотрудников", self.employee_count_var)
        self._add_labeled_entry(form, 1, "Дата отчета (YYYY-MM-DD)", self.report_date_var)
        self._add_labeled_entry(form, 2, "Минимум строк в отчете", self.min_rows_var)
        self._add_labeled_entry(form, 3, "Максимум строк в отчете", self.max_rows_var)

        ttk.Label(form, text="Формат выгрузки").grid(row=4, column=0, sticky=tk.W, padx=(0, 12), pady=6)
        formats_frame = ttk.Frame(form)
        formats_frame.grid(row=4, column=1, sticky=tk.W, pady=6)
        ttk.Checkbutton(formats_frame, text="CSV", variable=self.csv_var).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Checkbutton(formats_frame, text="Excel (XLSX)", variable=self.xlsx_var).pack(side=tk.LEFT)

        ttk.Label(form, text="Папка вывода").grid(row=5, column=0, sticky=tk.W, padx=(0, 12), pady=6)
        output_frame = ttk.Frame(form)
        output_frame.grid(row=5, column=1, sticky=tk.EW, pady=6)
        output_frame.columnconfigure(0, weight=1)

        output_entry = ttk.Entry(output_frame, textvariable=self.output_dir_var)
        output_entry.grid(row=0, column=0, sticky=tk.EW)
        ttk.Button(output_frame, text="Выбрать...", command=self._browse_output_dir).grid(row=0, column=1, padx=(8, 0))

        button_frame = ttk.Frame(container)
        button_frame.pack(fill=tk.X, pady=(16, 12))
        self.generate_button = ttk.Button(
            button_frame,
            text="Сгенерировать отчеты",
            command=self._handle_generate,
        )
        self.generate_button.pack(anchor=tk.W)

        ttk.Label(container, text="Статус выполнения").pack(anchor=tk.W, pady=(8, 6))
        self.log_widget = ScrolledText(container, height=16, wrap=tk.WORD, state=tk.DISABLED)
        self.log_widget.pack(fill=tk.BOTH, expand=True)

        self._append_log("Приложение готово к работе.")
        self._append_log(f"Папка вывода по умолчанию: {self._resolve_output_dir(self.output_dir_var.get())}")

    def _add_labeled_entry(self, parent: ttk.Frame, row: int, label: str, variable: tk.StringVar) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky=tk.W, padx=(0, 12), pady=6)
        ttk.Entry(parent, textvariable=variable).grid(row=row, column=1, sticky=tk.EW, pady=6)

    def _browse_output_dir(self) -> None:
        selected_path = filedialog.askdirectory(
            title="Выберите папку для сохранения отчетов",
            initialdir=str(self._resolve_output_dir(self.output_dir_var.get())),
        )
        if selected_path:
            self.output_dir_var.set(selected_path)

    def _handle_generate(self) -> None:
        try:
            # Валидация собрана в одном месте, чтобы GUI оставался тонким слоем над генератором.
            employee_count, report_date, min_rows, max_rows, output_dir, formats = self._read_form_values()
        except ValueError as error:
            messagebox.showerror("Ошибка ввода", str(error))
            self._append_log(f"Ошибка ввода: {error}")
            return

        self.generate_button.configure(state=tk.DISABLED)
        self._append_log("Запуск генерации...")

        try:
            summary = generate_all_reports(
                employee_count=employee_count,
                report_date=report_date,
                min_rows=min_rows,
                max_rows=max_rows,
                output_dir=output_dir,
                formats=formats,
            )
        except Exception as error:  # pragma: no cover - UI обработка
            messagebox.showerror("Ошибка генерации", str(error))
            self._append_log(f"Ошибка генерации: {error}")
        else:
            self._show_summary(summary)
        finally:
            self.generate_button.configure(state=tk.NORMAL)

    def _read_form_values(self) -> tuple[int, date, int, int, Path, tuple[str, ...]]:
        employee_count = self._parse_positive_int(self.employee_count_var.get(), "Количество сотрудников")
        min_rows = self._parse_positive_int(self.min_rows_var.get(), "Минимум строк в отчете")
        max_rows = self._parse_positive_int(self.max_rows_var.get(), "Максимум строк в отчете")
        if min_rows > max_rows:
            raise ValueError("Минимум строк не может быть больше максимума.")

        try:
            report_date = datetime.strptime(self.report_date_var.get().strip(), "%Y-%m-%d").date()
        except ValueError as error:
            raise ValueError("Дата должна быть в формате YYYY-MM-DD.") from error

        formats = self._collect_formats()
        output_dir = self._resolve_output_dir(self.output_dir_var.get())
        return employee_count, report_date, min_rows, max_rows, output_dir, formats

    def _parse_positive_int(self, raw_value: str, field_name: str) -> int:
        try:
            value = int(raw_value.strip())
        except ValueError as error:
            raise ValueError(f"{field_name}: ожидается целое число.") from error
        if value <= 0:
            raise ValueError(f"{field_name}: значение должно быть больше нуля.")
        return value

    def _collect_formats(self) -> tuple[str, ...]:
        formats: list[str] = []
        if self.csv_var.get():
            formats.append("csv")
        if self.xlsx_var.get():
            formats.append("xlsx")
        if not formats:
            raise ValueError("Выберите хотя бы один формат выгрузки.")
        return tuple(formats)

    def _resolve_output_dir(self, raw_path: str) -> Path:
        path = Path(raw_path.strip())
        if not path.is_absolute():
            path = (APP_DIR / path).resolve()
        return path

    def _show_summary(self, summary: GenerationSummary) -> None:
        self._append_log(f"Сотрудников создано: {summary.employees_count}")
        self._append_log(f"Наборов отчетов создано: {summary.report_count}")
        self._append_log(f"Файлов создано: {summary.files_created}")
        self._append_log(f"Форматы: {', '.join(summary.formats)}")
        self._append_log(f"Папка сохранения: {summary.output_dir}")

        if summary.errors:
            self._append_log("Ошибки при генерации:")
            for error in summary.errors:
                self._append_log(f" - {error}")
            messagebox.showwarning(
                "Генерация завершена с ошибками",
                f"Создано файлов: {summary.files_created}\nОшибок: {len(summary.errors)}",
            )
            return

        messagebox.showinfo(
            "Генерация завершена",
            "\n".join(
                (
                    f"Сотрудников: {summary.employees_count}",
                    f"Наборов отчетов: {summary.report_count}",
                    f"Файлов: {summary.files_created}",
                    f"Форматы: {', '.join(summary.formats)}",
                    f"Путь сохранения: {summary.output_dir}",
                )
            ),
        )

    def _append_log(self, message: str) -> None:
        self.log_widget.configure(state=tk.NORMAL)
        self.log_widget.insert(tk.END, message + "\n")
        self.log_widget.see(tk.END)
        self.log_widget.configure(state=tk.DISABLED)


if __name__ == "__main__":
    app = ReportGeneratorApp()
    app.mainloop()
