import polars as pl

from gridpulse.quality.config import DatasetName
from gridpulse.quality.models import QualityCheckResult


def check_completeness(
    dataset_name: DatasetName,
    dataframe: pl.DataFrame,
    required_columns: list[str],
    severity: str = "error",
) -> QualityCheckResult:
    if dataframe.is_empty():
        return QualityCheckResult(
            check_name="completeness",
            dataset_name=dataset_name,
            status="FAIL" if severity == "error" else "WARN",
            severity=severity,
            rows_checked=0,
            failed_rows=0,
            message="Dataset is empty",
            details={"empty_dataset": True},
        )

    missing_columns = sorted(set(required_columns) - set(dataframe.columns))

    if missing_columns:
        return QualityCheckResult(
            check_name="completeness",
            dataset_name=dataset_name,
            status="ERROR",
            severity=None,
            rows_checked=dataframe.height,
            failed_rows=0,
            message="Required columns are missing",
            details={"missing_columns": missing_columns},
        )

    null_counts = dataframe.select(
        [
            pl.col(column).null_count().alias(column)
            for column in required_columns
        ]
    ).row(0, named=True)

    empty_string_counts = {
        column: dataframe.filter(
            pl.col(column).str.strip_chars() == ""
        ).height
        for column in required_columns
        if dataframe.schema[column] == pl.String
    }

    failed_counts = {
        column: null_count + empty_string_counts.get(column, 0)
        for column, null_count in null_counts.items()
    }

    failed_counts = {
        column: count
        for column, count in failed_counts.items()
        if count > 0
    }

    failed_rows = (
        dataframe.select(
            pl.any_horizontal(
                [
                    pl.col(column).is_null()
                    | (
                        pl.col(column).str.strip_chars() == ""
                        if dataframe.schema[column] == pl.String
                        else pl.lit(False)
                    )
                    for column in required_columns
                ]
            ).sum()
        ).item()
        or 0
    )

    has_violation = bool(failed_counts)

    return QualityCheckResult(
        check_name="completeness",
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
            "Required fields are complete"
            if not has_violation
            else "Required fields contain null or empty values"
        ),
        details={
            "null_counts": null_counts,
            "empty_string_counts": empty_string_counts,
            "failed_counts": failed_counts,
        },
    )
