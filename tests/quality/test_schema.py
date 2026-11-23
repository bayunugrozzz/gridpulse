import polars as pl

from gridpulse.quality.checks.schema import check_schema
from gridpulse.silver.schemas import SILVER_SCHEMAS


def build_valid_dataframe(dataset_name: str) -> pl.DataFrame:
    schema = SILVER_SCHEMAS[dataset_name]

    values = {
        "location_id": ["bangkok"],
        "city": ["Bangkok"],
        "country": ["Thailand"],
        "entity_code": ["THA"],
        "timezone": ["Asia/Bangkok"],
        "requested_latitude": [13.7563],
        "requested_longitude": [100.5018],
        "latitude": [13.743409],
        "longitude": [100.495865],
        "elevation": [4.0],
        "observation_date": [__import__("datetime").date(2023, 1, 1)],
        "temperature_2m_mean": [28.0],
        "temperature_2m_max": [32.0],
        "temperature_2m_min": [24.0],
        "relative_humidity_2m_mean": [75.0],
        "precipitation_sum": [0.0],
        "wind_speed_10m_max": [12.0],
        "shortwave_radiation_sum": [18.0],
        "weather_code": [1],
    }

    return pl.DataFrame(
        {
            column: pl.Series(
                column,
                values[column],
                dtype=dtype,
            )
            for column, dtype in schema.items()
        }
    )


def test_schema_passes_for_valid_dataframe():
    dataframe = build_valid_dataframe("weather_daily")

    result = check_schema("weather_daily", dataframe)

    assert result.status == "PASS"
    assert result.failed_rows == 0
    assert result.details["missing_columns"] == []
    assert result.details["extra_columns"] == []
    assert result.details["type_mismatches"] == {}


def test_schema_fails_when_column_is_missing():
    dataframe = build_valid_dataframe("weather_daily").drop("weather_code")

    result = check_schema("weather_daily", dataframe)

    assert result.status == "FAIL"
    assert result.failed_rows == 1
    assert result.details["missing_columns"] == ["weather_code"]


def test_schema_fails_when_extra_column_exists():
    dataframe = build_valid_dataframe("weather_daily").with_columns(
        pl.lit("unexpected").alias("unexpected_column")
    )

    result = check_schema("weather_daily", dataframe)

    assert result.status == "FAIL"
    assert result.details["extra_columns"] == ["unexpected_column"]


def test_schema_fails_when_column_type_is_wrong():
    dataframe = build_valid_dataframe("weather_daily").with_columns(
        pl.col("weather_code").cast(pl.String)
    )

    result = check_schema("weather_daily", dataframe)

    assert result.status == "FAIL"
    assert result.details["type_mismatches"]["weather_code"] == {
        "expected": "Int64",
        "actual": "String",
    }


def test_schema_returns_error_for_unknown_dataset():
    dataframe = pl.DataFrame({"id": [1]})

    result = check_schema("unknown_dataset", dataframe)

    assert result.status == "ERROR"
    assert result.severity is None
    assert "Unknown dataset" in result.message


def test_schema_uses_warning_severity():
    dataframe = build_valid_dataframe("weather_daily").drop("weather_code")

    result = check_schema(
        "weather_daily",
        dataframe,
        severity="warning",
    )

    assert result.status == "WARN"
    assert result.severity == "warning"
