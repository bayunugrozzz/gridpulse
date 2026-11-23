import polars as pl

from gridpulse.quality.models import QualityCheckResult
from gridpulse.silver.schemas import SILVER_SCHEMAS


def check_schema(
    dataset_name: str,
    dataframe: pl.DataFrame,
    severity: str = "error",
) -> QualityCheckResult:
    expected_schema = SILVER_SCHEMAS.get(dataset_name)

    if expected_schema is None:
        return QualityCheckResult(
            check_name="schema",
            dataset_name=dataset_name,
            status="ERROR",
            severity=None,
            rows_checked=dataframe.height,
            failed_rows=0,
            message=f"Unknown dataset: {dataset_name}",
        )

    expected_columns = list(expected_schema.keys())
    actual_columns = dataframe.columns

    missing_columns = sorted(set(expected_columns) - set(actual_columns))
    extra_columns = sorted(set(actual_columns) - set(expected_columns))

    type_mismatches = {
        column: {
            "expected": str(expected_schema[column]),
            "actual": str(dataframe.schema[column]),
        }
        for column in expected_columns
        if column in dataframe.columns
        and dataframe.schema[column] != expected_schema[column]
    }

    has_violation = bool(
        missing_columns or extra_columns or type_mismatches
    )

    status = "PASS"

    if has_violation:
        status = "FAIL" if severity == "error" else "WARN"

    return QualityCheckResult(
        check_name="schema",
        dataset_name=dataset_name,
        status=status,
        severity=severity,
        rows_checked=dataframe.height,
        failed_rows=1 if has_violation else 0,
        message=(
            "Schema validation passed"
            if not has_violation
            else "Schema validation found differences"
        ),
        details={
            "expected_column_count": len(expected_columns),
            "actual_column_count": len(actual_columns),
            "missing_columns": missing_columns,
            "extra_columns": extra_columns,
            "type_mismatches": type_mismatches,
        },
    )
