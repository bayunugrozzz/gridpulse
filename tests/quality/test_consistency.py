from datetime import date

import polars as pl
import pytest

from gridpulse.quality.checks.consistency import (
    check_generation_emissions_consistency,
)


@pytest.fixture
def generation():
    return pl.DataFrame(
        {
            "entity_code": ["THA", "THA"],
            "date": [date(2023, 1, 1), date(2023, 2, 1)],
            "series": ["Coal", "Coal"],
            "entity": ["Thailand", "Thailand"],
            "is_aggregate_entity": [False, False],
            "is_aggregate_series": [False, False],
            "generation_twh": [10.0, 11.0],
        }
    )


@pytest.fixture
def emissions():
    return pl.DataFrame(
        {
            "entity_code": ["THA", "THA"],
            "date": [date(2023, 1, 1), date(2023, 2, 1)],
            "series": ["Coal", "Coal"],
            "entity": ["Thailand", "Thailand"],
            "is_aggregate_entity": [False, False],
            "is_aggregate_series": [False, False],
            "emissions_mtco2": [5.0, 5.5],
        }
    )


def test_consistent_datasets_pass(generation, emissions):
    result = check_generation_emissions_consistency(
        generation,
        emissions,
    )

    assert result.status == "PASS"
    assert result.failed_rows == 0
    assert result.details["common_key_count"] == 2


def test_generation_only_key_fails(generation, emissions):
    emissions = emissions.filter(
        pl.col("date") != date(2023, 2, 1)
    )

    result = check_generation_emissions_consistency(
        generation,
        emissions,
    )

    assert result.status == "FAIL"
    assert result.details["generation_only_key_count"] == 1
    assert result.details["emissions_only_key_count"] == 0


def test_emissions_only_key_fails(generation, emissions):
    generation = generation.filter(
        pl.col("date") != date(2023, 2, 1)
    )

    result = check_generation_emissions_consistency(
        generation,
        emissions,
    )

    assert result.status == "FAIL"
    assert result.details["generation_only_key_count"] == 0
    assert result.details["emissions_only_key_count"] == 1


def test_metadata_mismatch_fails(generation, emissions):
    emissions = emissions.with_columns(
        pl.when(pl.col("date") == date(2023, 1, 1))
        .then(pl.lit("Thailand Updated"))
        .otherwise(pl.col("entity"))
        .alias("entity")
    )

    result = check_generation_emissions_consistency(
        generation,
        emissions,
    )

    assert result.status == "FAIL"
    assert result.details["metadata_mismatch_count"] == 1


def test_aggregate_series_fails(generation, emissions):
    generation = generation.with_columns(
        pl.when(pl.col("date") == date(2023, 1, 1))
        .then(pl.lit(True))
        .otherwise(pl.col("is_aggregate_series"))
        .alias("is_aggregate_series")
    )

    result = check_generation_emissions_consistency(
        generation,
        emissions,
    )

    assert result.status == "FAIL"
    assert result.details["aggregate_generation_rows"] == 1


def test_aggregate_series_can_be_disabled(generation, emissions):
    generation = generation.with_columns(
        pl.lit(True).alias("is_aggregate_series")
    )

    result = check_generation_emissions_consistency(
        generation,
        emissions,
        require_non_aggregate_series=False,
    )

    assert result.status == "PASS"


def test_warning_severity_returns_warn(generation, emissions):
    emissions = emissions.filter(
        pl.col("date") != date(2023, 2, 1)
    )

    result = check_generation_emissions_consistency(
        generation,
        emissions,
        severity="warning",
    )

    assert result.status == "WARN"


def test_missing_required_column_returns_error(generation, emissions):
    generation = generation.drop("entity")

    result = check_generation_emissions_consistency(
        generation,
        emissions,
    )

    assert result.status == "ERROR"
    assert "entity" in result.details["missing_generation_columns"]


def test_null_consistency_column_returns_error(generation, emissions):
    generation = generation.with_columns(
        pl.when(pl.col("date") == date(2023, 1, 1))
        .then(pl.lit(None, dtype=pl.String))
        .otherwise(pl.col("entity"))
        .alias("entity")
    )

    result = check_generation_emissions_consistency(
        generation,
        emissions,
    )

    assert result.status == "ERROR"
    assert "entity" in result.details["null_columns"]["generation"]


def test_natural_key_comparison_can_be_disabled(generation, emissions):
    emissions = emissions.filter(
        pl.col("date") != date(2023, 2, 1)
    )

    result = check_generation_emissions_consistency(
        generation,
        emissions,
        compare_natural_keys=False,
    )

    assert result.status == "PASS"
    assert result.details["compare_natural_keys"] is False
    assert result.details["generation_only_key_count"] == 0
    assert result.details["emissions_only_key_count"] == 0