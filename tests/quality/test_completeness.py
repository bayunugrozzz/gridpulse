import polars as pl

from gridpulse.quality.checks.completeness import check_completeness


def test_completeness_passes_for_complete_data():
    dataframe = pl.DataFrame(
        {
            "entity_code": ["THA", "PHL"],
            "date": ["2023-01-01", "2023-02-01"],
            "demand_twh": [15.0, 16.0],
        }
    )

    result = check_completeness(
        "electricity_demand",
        dataframe,
        ["entity_code", "date", "demand_twh"],
    )

    assert result.status == "PASS"
    assert result.failed_rows == 0
    assert result.details["failed_counts"] == {}


def test_completeness_fails_for_empty_dataset():
    dataframe = pl.DataFrame(
        schema={
            "entity_code": pl.String,
            "date": pl.String,
            "demand_twh": pl.Float64,
        }
    )

    result = check_completeness(
        "electricity_demand",
        dataframe,
        ["entity_code", "date", "demand_twh"],
    )

    assert result.status == "FAIL"
    assert result.rows_checked == 0
    assert result.details["empty_dataset"] is True


def test_completeness_returns_error_for_missing_column():
    dataframe = pl.DataFrame(
        {
            "entity_code": ["THA"],
            "date": ["2023-01-01"],
        }
    )

    result = check_completeness(
        "electricity_demand",
        dataframe,
        ["entity_code", "date", "demand_twh"],
    )

    assert result.status == "ERROR"
    assert result.details["missing_columns"] == ["demand_twh"]


def test_completeness_detects_null_values():
    dataframe = pl.DataFrame(
        {
            "entity_code": ["THA", None, "AUS"],
            "date": ["2023-01-01", "2023-01-01", "2023-01-01"],
            "demand_twh": [15.0, 16.0, None],
        }
    )

    result = check_completeness(
        "electricity_demand",
        dataframe,
        ["entity_code", "date", "demand_twh"],
    )

    assert result.status == "FAIL"
    assert result.failed_rows == 2
    assert result.details["failed_counts"] == {
        "entity_code": 1,
        "demand_twh": 1,
    }


def test_completeness_detects_empty_strings():
    dataframe = pl.DataFrame(
        {
            "entity_code": ["THA", "  "],
            "date": ["2023-01-01", "2023-02-01"],
            "demand_twh": [15.0, 16.0],
        }
    )

    result = check_completeness(
        "electricity_demand",
        dataframe,
        ["entity_code", "date", "demand_twh"],
    )

    assert result.status == "FAIL"
    assert result.failed_rows == 1
    assert result.details["empty_string_counts"]["entity_code"] == 1


def test_completeness_ignores_nullable_weather_metrics():
    dataframe = pl.DataFrame(
        {
            "location_id": ["bangkok"],
            "city": ["Bangkok"],
            "country": ["Thailand"],
            "entity_code": ["THA"],
            "timezone": ["Asia/Bangkok"],
            "observation_date": [__import__("datetime").date(2023, 1, 1)],
            "temperature_2m_mean": [None],
            "precipitation_sum": [None],
        }
    )

    result = check_completeness(
        "weather_daily",
        dataframe,
        [
            "location_id",
            "city",
            "country",
            "entity_code",
            "timezone",
            "observation_date",
        ],
    )

    assert result.status == "PASS"
    assert result.failed_rows == 0


def test_completeness_uses_warning_severity():
    dataframe = pl.DataFrame(
        {
            "entity_code": [None],
            "date": ["2023-01-01"],
            "demand_twh": [15.0],
        }
    )

    result = check_completeness(
        "electricity_demand",
        dataframe,
        ["entity_code", "date", "demand_twh"],
        severity="warning",
    )

    assert result.status == "WARN"
    assert result.severity == "warning"
