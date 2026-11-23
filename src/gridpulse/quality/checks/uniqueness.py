import polars as pl

from gridpulse.quality.models import QualityCheckResult
from gridpulse.silver.schemas import NATURAL_KEYS


def check_uniqueness(
    dataset_name: str,
    dataframe: pl.DataFrame,
    severity: str = "error",
) -> QualityCheckResult:
    natural_keys = NATURAL_KEYS.get(dataset_name)

    if natural_keys is None:
        return QualityCheckResult(
            check_name="uniqueness",
            dataset_name=dataset_name,
            status="ERROR",
            severity=None,
            rows_checked=dataframe.height,
            failed_rows=0,
            message=f"Unknown dataset: {dataset_name}",
        )

    missing_columns = sorted(set(natural_keys) - set(dataframe.columns))

    if missing_columns:
        return QualityCheckResult(
            check_name="uniqueness",
            dataset_name=dataset_name,
            status="ERROR",
            severity=None,
            rows_checked=dataframe.height,
            failed_rows=0,
            message="Natural key columns are missing",
            details={
                "natural_keys": list(natural_keys),
                "missing_columns": missing_columns,
            },
        )

    if dataframe.is_empty():
        return QualityCheckResult(
            check_name="uniqueness",
            dataset_name=dataset_name,
            status="PASS",
            severity=severity,
            rows_checked=0,
            failed_rows=0,
            message="No duplicate natural keys found",
            details={
                "natural_keys": list(natural_keys),
                "duplicate_key_count": 0,
            },
        )

    duplicate_rows = dataframe.filter(
        pl.struct(list(natural_keys)).is_duplicated()
    )

    duplicate_key_count = (
        duplicate_rows.select(list(natural_keys))
        .unique()
        .height
    )

    failed_rows = duplicate_rows.height
    has_violation = failed_rows > 0

    return QualityCheckResult(
        check_name="uniqueness",
        dataset_name=dataset_name,
        status=(
            ("FAIL" if severity == "error" else "WARN")
            if has_violation
            else "PASS"
        ),
        severity=severity,
        rows_checked=dataframe.height,
        failed_rows=failed_rows,
        message=(
            "Natural keys are unique"
            if not has_violation
            else "Duplicate natural keys found"
        ),
        details={
            "natural_keys": list(natural_keys),
            "duplicate_key_count": duplicate_key_count,
        },
    )
