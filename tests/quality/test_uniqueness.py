import polars as pl

from gridpulse.quality.checks.uniqueness import check_uniqueness


def test_uniqueness_passes_for_unique_natural_keys():
    dataframe = pl.DataFrame(
        {
            "entity_code": ["THA", "PHL", "AUS"],
            "date": [
                "2023-01-01",
                "2023-01-01",
                "2023-01-01",
            ],
            "demand_twh": [15.0, 16.0, 17.0],
        }
    )

    result = check_uniqueness("electricity_demand", dataframe)

    assert result.status == "PASS"
    assert result.failed_rows == 0
    assert result.details["duplicate_key_count"] == 0
    assert result.details["natural_keys"] == ["entity_code", "date"]


def test_uniqueness_fails_for_duplicate_natural_keys():
    dataframe = pl.DataFrame(
        {
            "entity_code": ["THA", "THA", "PHL"],
            "date": [
                "2023-01-01",
                "2023-01-01",
                "2023-01-01",
            ],
            "demand_twh": [15.0, 15.5, 16.0],
        }
    )

    result = check_uniqueness("electricity_demand", dataframe)

    assert result.status == "FAIL"
    assert result.failed_rows == 2
    assert result.details["duplicate_key_count"] == 1


def test_uniqueness_returns_error_for_missing_natural_key():
    dataframe = pl.DataFrame(
        {
            "entity_code": ["THA"],
            "demand_twh": [15.0],
        }
    )

    result = check_uniqueness("electricity_demand", dataframe)

    assert result.status == "ERROR"
    assert result.severity is None
    assert result.details["missing_columns"] == ["date"]


def test_uniqueness_passes_for_empty_dataset():
    dataframe = pl.DataFrame(
        schema={
            "entity_code": pl.String,
            "date": pl.String,
            "demand_twh": pl.Float64,
        }
    )

    result = check_uniqueness("electricity_demand", dataframe)

    assert result.status == "PASS"
    assert result.rows_checked == 0
    assert result.failed_rows == 0
    assert result.details["duplicate_key_count"] == 0


def test_uniqueness_uses_warning_severity():
    dataframe = pl.DataFrame(
        {
            "entity_code": ["THA", "THA"],
            "date": ["2023-01-01", "2023-01-01"],
            "demand_twh": [15.0, 15.5],
        }
    )

    result = check_uniqueness(
        "electricity_demand",
        dataframe,
        severity="warning",
    )

    assert result.status == "WARN"
    assert result.severity == "warning"


def test_uniqueness_returns_error_for_unknown_dataset():
    dataframe = pl.DataFrame({"id": [1]})

    result = check_uniqueness("unknown_dataset", dataframe)

    assert result.status == "ERROR"
    assert result.severity is None
    assert "Unknown dataset" in result.message
