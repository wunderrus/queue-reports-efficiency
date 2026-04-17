from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final


@dataclass(frozen=True)
class DirtyProfile:
    """Настройки для намеренно "грязных" данных."""

    missing_processing_ratio: float = 0.0
    duplicate_operation_ratio: float = 0.0
    outlier_service_ratio: float = 0.0
    outlier_processing_ratio: float = 0.0
    operation_type_variant_ratio: float = 0.0
    operation_type_variants: tuple[str, ...] = field(default_factory=tuple)
    service_time_outlier_range: tuple[int, int] | None = None
    processing_time_outlier_range: tuple[int, int] | None = None


@dataclass(frozen=True)
class SourceProfile:
    """Профиль генерации для одного источника отчетов."""

    code: str
    description: str
    operation_types: tuple[str, ...]
    service_time_range: tuple[int, int]
    processing_time_range: tuple[int, int]
    row_share_range: tuple[float, float]
    dirty: DirtyProfile = field(default_factory=DirtyProfile)


REPORT_COLUMNS: Final[tuple[str, ...]] = (
    "date",
    "employee_id",
    "employee_name",
    "source",
    "operation_id",
    "operation_type",
    "service_time_sec",
    "processing_time_sec",
)


SOURCE_PROFILES: Final[dict[str, SourceProfile]] = {
    "source_1": SourceProfile(
        code="source_1",
        description="Быстрые массовые операции",
        operation_types=("Выдача талона", "Справка", "Выдача карты"),
        service_time_range=(20, 90),
        processing_time_range=(5, 40),
        row_share_range=(0.65, 1.0),
    ),
    "source_2": SourceProfile(
        code="source_2",
        description="Стандартные офисные операции",
        operation_types=("Открытие счета", "Платеж", "Переоформление"),
        service_time_range=(60, 240),
        processing_time_range=(20, 120),
        row_share_range=(0.4, 0.75),
    ),
    "source_3": SourceProfile(
        code="source_3",
        description="Сложные и долгие операции",
        operation_types=("Идентификация", "Договор", "Проблемный клиент"),
        service_time_range=(180, 900),
        processing_time_range=(60, 300),
        row_share_range=(0.1, 0.4),
    ),
    "source_4": SourceProfile(
        code="source_4",
        description='Нестабильный источник с "грязными" данными',
        operation_types=("Выдача карты", "Платеж", "Идентификация", "Справка"),
        service_time_range=(30, 360),
        processing_time_range=(0, 220),
        row_share_range=(0.25, 0.95),
        dirty=DirtyProfile(
            missing_processing_ratio=0.15,
            duplicate_operation_ratio=0.12,
            outlier_service_ratio=0.1,
            outlier_processing_ratio=0.1,
            operation_type_variant_ratio=0.35,
            operation_type_variants=(
                "Выдача карты",
                "выдача карты",
                "Выдача_карты",
                "Платеж",
                "платеж",
                "Переоформление",
                "Идентификация",
                "идентификация",
            ),
            service_time_outlier_range=(361, 1200),
            processing_time_outlier_range=(221, 400),
        ),
    ),
}


SOURCE_ORDER: Final[tuple[str, ...]] = tuple(SOURCE_PROFILES.keys())

