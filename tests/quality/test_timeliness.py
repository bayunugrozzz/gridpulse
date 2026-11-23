from datetime import date

import polars as pl

from gridpulse.quality.checks.timeliness import check_timeliness


def test_weather_complete_daily_coverage_passes():
    dataframe = pl.DataFrame(
        {
            "location_id": ["bangkok"] * 3,
            "observation_date": [
                date(2025, 1, 1),
                date(2025, 1, 2),
                date(2025, 1, 3),
            ],
        }
    )

    result = check_timeliness(
        dataset_name="weather_daily",
        dataframe=dataframe,
        start_date=date(2025, 1, 1),
        end_date=date(2025, 1, 3),
    )

    assert result.status == "PASS"
    assert result.failed_rows == 0


def test_weather_missing_date_returns_warning():
    dataframe = pl.DataFrame(
        {
            "location_id": ["bangkok", "bangkok"],
            "observation_date": [
                date(2025, 1, 1),
                date(2025, 1, 3),
            ],
        }
    )

    result = check_timeliness(
        dataset_name="weather_daily",
        dataframe=dataframe,
        start_date=date(2025, 1, 1),
        end_date=date(2025, 1, 3),
    )

    assert result.status == "WARN"
    assert result.failed_rows == 1
    assert result.details["missing_dates_by_group"]["bangkok"] == [
        "2025-01-02"
    ]


def test_ember_complete_monthly_coverage_passes():
    dataframe = pl.DataFrame(
        {
            "entity_code": ["THA"] * 3,
            "date": [
                date(2025, 1, 1),
                date(2025, 2, 1),
                date(2025, 3, 1),
            ],
        }
    )

    result = check_timeliness(
        dataset_name="electricity_generation",
        dataframe=dataframe,
        start_date=date(2025, 1, 1),
        end_date=date(2025, 3, 31),
    )

    assert result.status == "PASS"
    assert result.failed_rows == 0


def test_ember_missing_month_returns_warning():
    dataframe = pl.DataFrame(
        {
            "entity_code": ["THA", "THA"],
            "date": [
                date(2025, 1, 1),
                date(2025, 3, 1),
            ],
        }
    )

    result = check_timeliness(
        dataset_name="electricity_generation",
        dataframe=dataframe,
        start_date=date(2025, 1, 1),
        end_date=date(2025, 3, 31),
    )

    assert result.status == "WARN"
    assert result.details["missing_dates_by_group"]["THA"] == [
        "2025-02-01"
    ]


def test_ember_non_month_start_date_returns_warning():
    dataframe = pl.DataFrame(
        {
            "entity_code": ["THA"],
            "date": [date(2025, 1, 15)],
        }
    )

    result = check_timeliness(
        dataset_name="electricity_generation",
        dataframe=dataframe,
        start_date=date(2025, 1, 1),
        end_date=date(2025, 1, 31),
    )

    assert result.status == "WARN"
    assert result.details["invalid_month_start_dates"] == [
        "2025-01-15"
    ]


def test_date_outside_analysis_period_returns_warning():
    dataframe = pl.DataFrame(
        {
            "location_id": ["bangkok", "bangkok"],
            "observation_date": [
                date(2024, 12, 31),
                date(2025, 1, 1),
            ],
        }
    )

    result = check_timeliness(
        dataset_name="weather_daily",
        dataframe=dataframe,
        start_date=date(2025, 1, 1),
        end_date=date(2025, 1, 1),
    )

    assert result.status == "WARN"
    assert result.details["out_of_period_dates"] == ["2024-12-31"]


def test_missing_required_column_returns_error():
    dataframe = pl.DataFrame(
        {
            "location_id": ["bangkok"],
        }
    )

    result = check_timeliness(
        dataset_name="weather_daily",
        dataframe=dataframe,
        start_date=date(2025, 1, 1),
        end_date=date(2025, 1, 1),
    )

    assert result.status == "ERROR"
    assert result.details["missing_columns"] == ["observation_date"]


def test_non_date_column_type_returns_error():
    dataframe = pl.DataFrame(
        {
            "location_id": ["bangkok"],
            "observation_date": ["2025-01-01"],
        }
    )

    result = check_timeliness(
        dataset_name="weather_daily",
        dataframe=dataframe,
        start_date=date(2025, 1, 1),
        end_date=date(2025, 1, 1),
    )

    assert result.status == "ERROR"
    assert result.details["actual_type"] == "String"


def test_missing_group_value_returns_error():
    dataframe = pl.DataFrame(
        {
            "location_id": [None],
            "observation_date": [date(2025, 1, 1)],
        },
        schema={
            "location_id": pl.String,
            "observation_date": pl.Date,
        },
    )

    result = check_timeliness(
        dataset_name="weather_daily",
        dataframe=dataframe,
        start_date=date(2025, 1, 1),
        end_date=date(2025, 1, 1),
    )

    assert result.status == "ERROR"
    assert result.details["group_column"] == "location_id"


def test_analysis_period_check_can_be_disabled():
    dataframe = pl.DataFrame(
        {
            "location_id": ["bangkok"],
            "observation_date": [date(2024, 12, 31)],
        }
    )

    result = check_timeliness(
        dataset_name="weather_daily",
        dataframe=dataframe,
        start_date=date(2025, 1, 1),
        end_date=date(2025, 1, 1),
        enforce_analysis_period=False,
    )

    assert result.status == "PASS"
