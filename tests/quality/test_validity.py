import polars as pl

from gridpulse.quality.checks.validity import check_validity
from gridpulse.quality.config import NumericRangeConfig


def test_valid_values_pass():
    dataframe = pl.DataFrame(
        {
            "generation_twh": [10.0, 20.0, 30.0],
        }
    )

    result = check_validity(
        dataset_name="electricity_generation",
        dataframe=dataframe,
        rules={
            "generation_twh": NumericRangeConfig(min=0),
        },
    )

    assert result.status == "PASS"
    assert result.failed_rows == 0


def test_values_below_minimum_fail():
    dataframe = pl.DataFrame(
        {
            "generation_twh": [10.0, -5.0, 30.0],
        }
    )

    result = check_validity(
        dataset_name="electricity_generation",
        dataframe=dataframe,
        rules={
            "generation_twh": NumericRangeConfig(min=0),
        },
    )

    assert result.status == "FAIL"
    assert result.failed_rows == 1
    assert result.details["violations"]["generation_twh"]["invalid_count"] == 1


def test_values_above_maximum_fail():
    dataframe = pl.DataFrame(
        {
            "share_of_generation_pct": [10.0, 105.0, 30.0],
        }
    )

    result = check_validity(
        dataset_name="electricity_generation",
        dataframe=dataframe,
        rules={
            "share_of_generation_pct": NumericRangeConfig(
                min=0,
                max=100,
            ),
        },
    )

    assert result.status == "FAIL"
    assert result.failed_rows == 1


def test_net_imports_negative_value_is_excluded():
    dataframe = pl.DataFrame(
        {
            "series": ["Coal", "Net imports", "Solar"],
            "generation_twh": [10.0, -5.0, 20.0],
        }
    )

    result = check_validity(
        dataset_name="electricity_generation",
        dataframe=dataframe,
        rules={
            "generation_twh": NumericRangeConfig(
                min=0,
                exclude_when={"series": "Net imports"},
            ),
        },
    )

    assert result.status == "PASS"
    assert result.failed_rows == 0


def test_negative_value_in_other_series_still_fails():
    dataframe = pl.DataFrame(
        {
            "series": ["Coal", "Net imports", "Solar"],
            "generation_twh": [-10.0, -5.0, 20.0],
        }
    )

    result = check_validity(
        dataset_name="electricity_generation",
        dataframe=dataframe,
        rules={
            "generation_twh": NumericRangeConfig(
                min=0,
                exclude_when={"series": "Net imports"},
            ),
        },
    )

    assert result.status == "FAIL"
    assert result.failed_rows == 1


def test_missing_validity_column_returns_error():
    dataframe = pl.DataFrame(
        {
            "series": ["Coal"],
        }
    )

    result = check_validity(
        dataset_name="electricity_generation",
        dataframe=dataframe,
        rules={
            "generation_twh": NumericRangeConfig(min=0),
        },
    )

    assert result.status == "ERROR"
    assert result.details["missing_columns"] == ["generation_twh"]


def test_missing_exclusion_column_returns_error():
    dataframe = pl.DataFrame(
        {
            "generation_twh": [-5.0],
        }
    )

    result = check_validity(
        dataset_name="electricity_generation",
        dataframe=dataframe,
        rules={
            "generation_twh": NumericRangeConfig(
                min=0,
                exclude_when={"series": "Net imports"},
            ),
        },
    )

    assert result.status == "ERROR"
    assert result.details["missing_exclusion_columns"] == ["series"]


def test_warning_severity_returns_warn():
    dataframe = pl.DataFrame(
        {
            "generation_twh": [-5.0],
        }
    )

    result = check_validity(
        dataset_name="electricity_generation",
        dataframe=dataframe,
        rules={
            "generation_twh": NumericRangeConfig(min=0),
        },
        severity="warning",
    )

    assert result.status == "WARN"
    assert result.failed_rows == 1
