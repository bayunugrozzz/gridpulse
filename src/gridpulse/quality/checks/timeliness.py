from datetime import date, timedelta

import polars as pl

from gridpulse.quality.models import QualityCheckResult

DATE_COLUMNS = {
    "weather_daily": "observation_date",
    "electricity_generation": "date",
    "power_sector_emissions": "date",
    "carbon_intensity": "date",
    "electricity_demand": "date",
}

GROUP_COLUMNS = {
    "weather_daily": "location_id",
    "electricity_generation": "entity_code",
    "power_sector_emissions": "entity_code",
    "carbon_intensity": "entity_code",
    "electricity_demand": "entity_code",
}


def _expected_dates(
    start_date: date,
    end_date: date,
    dataset_name: str,
) -> list[date]:
    if dataset_name == "weather_daily":
        dates = []
        current_date = start_date

        while current_date <= end_date:
            dates.append(current_date)
            current_date += timedelta(days=1)

        return dates

    dates = []
    year = start_date.year
    month = start_date.month

    while (year, month) <= (end_date.year, end_date.month):
        dates.append(date(year, month, 1))

        if month == 12:
            year += 1
            month = 1
        else:
            month += 1

    return dates


def check_timeliness(
    dataset_name: str,
    dataframe: pl.DataFrame,
    start_date: date,
    end_date: date,
    enforce_analysis_period: bool = True,
    enforce_month_start: bool = True,
    severity: str = "warning",
) -> QualityCheckResult:
    date_column = DATE_COLUMNS.get(dataset_name)
    group_column = GROUP_COLUMNS.get(dataset_name)

    if date_column is None or group_column is None:
        return QualityCheckResult(
            check_name="timeliness",
            dataset_name=dataset_name,
            status="ERROR",
            severity=None,
            rows_checked=dataframe.height,
            failed_rows=0,
            message=f"Unknown dataset: {dataset_name}",
        )

    required_columns = [date_column, group_column]
    missing_columns = sorted(
        set(required_columns) - set(dataframe.columns)
    )

    if missing_columns:
        return QualityCheckResult(
            check_name="timeliness",
            dataset_name=dataset_name,
            status="ERROR",
            severity=None,
            rows_checked=dataframe.height,
            failed_rows=0,
            message="Required timeliness columns are missing",
            details={"missing_columns": missing_columns},
        )

    if dataframe.schema[date_column] != pl.Date:
        return QualityCheckResult(
            check_name="timeliness",
            dataset_name=dataset_name,
            status="ERROR",
            severity=None,
            rows_checked=dataframe.height,
            failed_rows=0,
            message="Timeliness date column must use Date type",
            details={
                "date_column": date_column,
                "actual_type": str(dataframe.schema[date_column]),
            },
        )

    if dataframe.is_empty():
        return QualityCheckResult(
            check_name="timeliness",
            dataset_name=dataset_name,
            status="PASS",
            severity=severity,
            rows_checked=0,
            failed_rows=0,
            message="No timeliness violations found",
        )

    if dataframe[date_column].null_count() > 0:
        return QualityCheckResult(
            check_name="timeliness",
            dataset_name=dataset_name,
            status="ERROR",
            severity=None,
            rows_checked=dataframe.height,
            failed_rows=0,
            message="Date column contains null values",
        )

    if dataframe[group_column].null_count() > 0:
        return QualityCheckResult(
            check_name="timeliness",
            dataset_name=dataset_name,
            status="ERROR",
            severity=None,
            rows_checked=dataframe.height,
            failed_rows=0,
            message="Grouping column contains null values",
            details={"group_column": group_column},
        )

    expected_dates = (
        _expected_dates(start_date, end_date, dataset_name)
        if enforce_analysis_period
        else []
    )
    expected_date_set = set(expected_dates)

    out_of_period = []

    if enforce_analysis_period:
        out_of_period = dataframe.filter(
            (pl.col(date_column) < start_date)
            | (pl.col(date_column) > end_date)
        ).get_column(date_column).to_list()

    invalid_month_start = []

    if (
        dataset_name != "weather_daily"
        and enforce_month_start
    ):
        invalid_month_start = dataframe.filter(
            pl.col(date_column).dt.day() != 1
        ).get_column(date_column).to_list()

    missing_dates = {}

    for group_value in dataframe[group_column].unique().to_list():
        observed_dates = set(
            dataframe.filter(
                pl.col(group_column) == group_value
            ).get_column(date_column).to_list()
        )

        missing = sorted(expected_date_set - observed_dates)

        if missing:
            missing_dates[str(group_value)] = [
                value.isoformat() for value in missing
            ]

    missing_date_count = sum(
        len(values) for values in missing_dates.values()
    )

    failed_rows = (
        len(out_of_period)
        + len(invalid_month_start)
        + missing_date_count
    )

    has_violation = failed_rows > 0

    return QualityCheckResult(
        check_name="timeliness",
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
            "Date coverage and frequency are valid"
            if not has_violation
            else "Date coverage or frequency violations found"
        ),
        details={
            "analysis_period": {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
            },
            "out_of_period_dates": [
                value.isoformat() for value in out_of_period
            ],
            "invalid_month_start_dates": [
                value.isoformat() for value in invalid_month_start
            ],
            "missing_dates_by_group": missing_dates,
            "missing_date_count": missing_date_count,
        },
    )
