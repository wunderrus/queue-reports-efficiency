from __future__ import annotations

from pathlib import Path
import logging

from aggregator import process_reports
from config import INPUT_DIR, OUTPUT_DIR
from excel_export import export_daily_summary


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s: %(message)s",
    )


def main() -> int:
    configure_logging()
    logger = logging.getLogger(__name__)

    input_dir = Path(INPUT_DIR)
    output_dir = Path(OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)
    locked_outputs = cleanup_existing_outputs(output_dir)

    logger.info("Input directory: %s", input_dir)
    logger.info("Output directory: %s", output_dir)

    if locked_outputs:
        logger.error("Закройте открытые итоговые Excel-файлы и повторите запуск:")
        for path in locked_outputs:
            logger.error("- %s", path)
        return 1

    daily_results = process_reports(input_dir)
    created_files: list[Path] = []

    for result in daily_results:
        output_path = output_dir / f"summary_{result.summary_date}.xlsx"
        try:
            export_daily_summary(result, output_path)
        except PermissionError:
            logger.error("Не удалось записать %s: файл открыт в Excel или недоступен.", output_path)
            return 1
        created_files.append(output_path)
        logger.info("Created %s", output_path.name)

    successful_files_read = sum(result.log.read_file_count for result in daily_results)

    print(f"Дат обработано: {len(daily_results)}")
    print(f"Файлов прочитано: {successful_files_read}")
    print("Созданные файлы:")
    for output_path in created_files:
        print(f"- {output_path}")

    return 0


def cleanup_existing_outputs(output_dir: Path) -> list[Path]:
    locked_files: list[Path] = []
    for path in output_dir.glob("summary_*.xlsx"):
        try:
            path.unlink(missing_ok=True)
        except PermissionError:
            locked_files.append(path)
    return locked_files


if __name__ == "__main__":
    raise SystemExit(main())
