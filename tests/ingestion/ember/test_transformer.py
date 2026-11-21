from datetime import date

import polars as pl
import pytest

from gridpulse.ingestion.ember.models import (
    EmberCarbonIntensityResponse,
    EmberDemandResponse,
    EmberEmissionsResponse,
    EmberGenerationResponse,
)
from gridpulse.ingestion.ember.transformer import (
    transform_ember_response,
)


@pytest.fixture
def base_record():
    return {
        "entity": "Australia",
        "entity_code": "AUS",
        "is_aggregate_entity": False,
        "date": date(2023, 1, 1),
    }


@pytest.mark.parametrize(
    ("response_class", "extra_fields", "expected_columns"),
    [
        (
            EmberGenerationResponse,
            {
                "series": "Bioenergy",
                "is_aggregate_series": False,
                "generation_twh": 0.02,
                "share_of_generation_pct": 0.08,
            },
            [
                "entity",
                "entity_code",
                "is_aggregate_entity",
                "date",
                "series",
                "is_aggregate_series",
                "generation_twh",
                "share_of_generation_pct",
            ],
        ),
        (
            EmberEmissionsResponse,
            {
                "series": "Bioenergy",
                "is_aggregate_series": False,
                "emissions_mtco2": 0.0,
                "share_of_emissions_pct": 0.03,
            },
            [
                "entity",
                "entity_code",
                "is_aggregate_entity",
                "date",
                "series",
                "is_aggregate_series",
                "emissions_mtco2",
                "share_of_emissions_pct",
            ],
        ),
        (
            EmberCarbonIntensityResponse,
            {
                "emissions_intensity_gco2_per_kwh": 574.68,
            },
            [
                "entity",
                "entity_code",
                "is_aggregate_entity",
                "date",
                "emissions_intensity_gco2_per_kwh",
            ],
        ),
        (
            EmberDemandResponse,
            {
                "demand_twh": 19.92,
            },
            [
                "entity",
                "entity_code",
                "is_aggregate_entity",
                "date",
                "demand_twh",
            ],
        ),
    ],
)
def test_transformer_returns_expected_shape_and_columns(
    base_record,
    response_class,
    extra_fields,
    expected_columns,
):
    response = response_class(
        stats={},
        data=[{**base_record, **extra_fields}],
    )

    df = transform_ember_response(response)

    assert df.height == 1
    assert df.columns == expected_columns


@pytest.mark.parametrize(
    "response_class",
    [
        EmberGenerationResponse,
        EmberEmissionsResponse,
        EmberCarbonIntensityResponse,
        EmberDemandResponse,
    ],
)
def test_transformer_preserves_common_fields(
    base_record,
    response_class,
):
    extra_fields = {
        EmberGenerationResponse: {
            "series": "Bioenergy",
            "is_aggregate_series": False,
            "generation_twh": 0.02,
            "share_of_generation_pct": 0.08,
        },
        EmberEmissionsResponse: {
            "series": "Bioenergy",
            "is_aggregate_series": False,
            "emissions_mtco2": 0.0,
            "share_of_emissions_pct": 0.03,
        },
        EmberCarbonIntensityResponse: {
            "emissions_intensity_gco2_per_kwh": 574.68,
        },
        EmberDemandResponse: {
            "demand_twh": 19.92,
        },
    }

    response = response_class(
        stats={},
        data=[{**base_record, **extra_fields[response_class]}],
    )

    df = transform_ember_response(response)

    assert df["entity"].to_list() == ["Australia"]
    assert df["entity_code"].to_list() == ["AUS"]
    assert df["is_aggregate_entity"].to_list() == [False]
    assert df["date"].to_list() == [date(2023, 1, 1)]


@pytest.mark.parametrize(
    "response_class",
    [
        EmberGenerationResponse,
        EmberEmissionsResponse,
        EmberCarbonIntensityResponse,
        EmberDemandResponse,
    ],
)
def test_transformer_preserves_data_types(
    base_record,
    response_class,
):
    extra_fields = {
        EmberGenerationResponse: {
            "series": "Bioenergy",
            "is_aggregate_series": False,
            "generation_twh": 0.02,
            "share_of_generation_pct": 0.08,
        },
        EmberEmissionsResponse: {
            "series": "Bioenergy",
            "is_aggregate_series": False,
            "emissions_mtco2": 0.0,
            "share_of_emissions_pct": 0.03,
        },
        EmberCarbonIntensityResponse: {
            "emissions_intensity_gco2_per_kwh": 574.68,
        },
        EmberDemandResponse: {
            "demand_twh": 19.92,
        },
    }

    response = response_class(
        stats={},
        data=[{**base_record, **extra_fields[response_class]}],
    )

    df = transform_ember_response(response)

    assert df.schema["entity"] == pl.String
    assert df.schema["entity_code"] == pl.String
    assert df.schema["is_aggregate_entity"] == pl.Boolean
    assert df.schema["date"] == pl.Date

    if response_class in {
        EmberGenerationResponse,
        EmberEmissionsResponse,
    }:
        assert df.schema["series"] == pl.String
        assert df.schema["is_aggregate_series"] == pl.Boolean


def test_transformer_preserves_metric_values(base_record):
    response = EmberGenerationResponse(
        stats={},
        data=[
            {
                **base_record,
                "series": "Bioenergy",
                "is_aggregate_series": False,
                "generation_twh": 0.02,
                "share_of_generation_pct": 0.08,
            }
        ],
    )

    df = transform_ember_response(response)

    assert df["series"].to_list() == ["Bioenergy"]
    assert df["generation_twh"].to_list() == [0.02]
    assert df["share_of_generation_pct"].to_list() == [0.08]


def test_transformer_rejects_unsupported_response():
    with pytest.raises(TypeError, match="Unsupported Ember response type"):
        transform_ember_response(object())
