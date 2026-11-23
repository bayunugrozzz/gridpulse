import polars as pl

from gridpulse.quality.config import NumericRangeConfig
from gridpulse.quality.models import QualityCheckResult


def check_validity(
    dataset_name: str,
    dataframe: pl.DataFrame,
    rules: dict[str, NumericRangeConfig],
    severity: str = "error",
) -> QualityCheckResult:
    configured_columns = list(rules)
    missing_columns = sorted(
        set(configured_columns) - set(dataframe.columns)
    )

    if missing_columns:
        return QualityCheckResult(
            check_name="validity",
            dataset_name=dataset_name,
            status="ERROR",
            severity=None,
            rows_checked=dataframe.height,
            failed_rows=0,
            message="Configured validity columns are missing",
            details={"missing_columns": missing_columns},
        )

    exclusion_columns = {
        column
        for rule in rules.values()
        for column in rule.exclude_when
    }
    missing_exclusion_columns = sorted(
        exclusion_columns - set(dataframe.columns)
    )

    if missing_exclusion_columns:
        return QualityCheckResult(
            check_name="validity",
            dataset_name=dataset_name,
            status="ERROR",
            severity=None,
            rows_checked=dataframe.height,
            failed_rows=0,
            message="Configured exclusion columns are missing",
            details={
                "missing_exclusion_columns": missing_exclusion_columns,
            },
        )

    non_numeric_columns = sorted(
        column
        for column in configured_columns
        if not dataframe.schema[column].is_numeric()
    )

    if non_numeric_columns:
        return QualityCheckResult(
            check_name="validity",
            dataset_name=dataset_name,
            status="ERROR",
            severity=None,
            rows_checked=dataframe.height,
            failed_rows=0,
            message="Validity rules require numeric columns",
            details={"non_numeric_columns": non_numeric_columns},
        )

    violations: dict[str, dict[str, int]] = {}
    invalid_row_masks = []

    for column, rule in rules.items():
        expression = pl.lit(False)

        if rule.min is not None:
            expression |= pl.col(column) < rule.min

        if rule.max is not None:
            expression |= pl.col(column) > rule.max

        for exclusion_column, exclusion_value in rule.exclude_when.items():
            expression &= pl.col(exclusion_column) != exclusion_value

        invalid_count = dataframe.filter(expression).height

        if invalid_count:
            violations[column] = {"invalid_count": invalid_count}

        invalid_row_masks.append(expression.fill_null(False))

    failed_rows = (
        dataframe.select(
            pl.any_horizontal(invalid_row_masks).sum()
        ).item()
        or 0
    ) if invalid_row_masks else 0

    has_violation = failed_rows > 0

    return QualityCheckResult(
        check_name="validity",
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
            "All configured values are within valid ranges"
            if not has_violation
            else "Values outside configured ranges were found"
        ),
        details={"violations": violations},
    )
