from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

QualityStatus = Literal["PASS", "WARN", "FAIL", "ERROR"]
QualitySeverity = Literal["error", "warning"]


@dataclass(frozen=True)
class QualityCheckResult:
    check_name: str
    dataset_name: str | None
    status: QualityStatus
    severity: QualitySeverity | None
    rows_checked: int
    failed_rows: int
    message: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class DatasetQualityResult:
    dataset_name: str
    status: QualityStatus
    row_count: int
    checks: tuple[QualityCheckResult, ...]


@dataclass(frozen=True)
class QualityReport:
    run_id: str
    executed_at: datetime
    status: QualityStatus
    dataset_results: tuple[DatasetQualityResult, ...]
    checks: tuple[QualityCheckResult, ...]
