import json
from datetime import date

import polars as pl
import pytest

from gridpulse.config.loader import load_locations_config
from gridpulse.ingestion.ember.models import EmberDataset
from gridpulse.silver.models import SilverDatasetResult, SilverRunResult
from gridpulse.silver.schemas import NATURAL_KEYS, SILVER_SCHEMAS
from gridpulse.silver.transformer import (
    SilverTransformer,
    SilverTransformerError,
)


@pytest.fixture
def transformer():
    return SilverTransformer(load_locations_config())


def weather_payload(location, dates=None):
    dates = dates or ["2023-01-01", "2023-01-02"]

    return json.dumps(
        {
            "latitude": location.latitude - 0.01,
            "longitude": location.longitude - 0.01,
            "generationtime_ms": 0.2,
            "utc_offset_seconds": 25200,
            "timezone": location.timezone,
            "timezone_abbreviation": "GMT+7",
            "elevation": 4.0,
            "daily_units": {
                "time": "iso8601",
                "temperature_2m_mean": "°C",
                "temperature_2m_max": "°C",
                "temperature_2m_min": "°C",
                "relative_humidity_2m_mean": "%",
                "precipitation_sum": "mm",
                "wind_speed_10m_max": "km/h",
                "shortwave_radiation_sum": "MJ/m²",
                "weather_code": "wmo code",
            },
            "daily": {
                "time": dates,
                "temperature_2m_mean": [25.0, None][: len(dates)],
                "temperature_2m_max": [30.0, 31.0][: len(dates)],
                "temperature_2m_min": [22.0, 23.0][: len(dates)],
                "relative_humidity_2m_mean": [80.0, 78.0][: len(dates)],
                "precipitation_sum": [0.0, 1.2][: len(dates)],
                "wind_speed_10m_max": [12.0, 14.0][: len(dates)],
                "shortwave_radiation_sum": [18.0, 19.0][: len(dates)],
                "weather_code": [1, 2][: len(dates)],
            },
        }
    ).encode()


def ember_payload(dataset: EmberDataset, records=None):
    base_record = {
        "entity": "Australia",
        "entity_code": "AUS",
        "is_aggregate_entity": False,
        "date": "2023-01-01",
    }

    extra_fields = {
        "electricity-generation": {
            "series": "Bioenergy",
            "is_aggregate_series": False,
            "generation_twh": 0.02,
            "share_of_generation_pct": 0.08,
        },
        "power-sector-emissions": {
            "series": "Bioenergy",
            "is_aggregate_series": False,
            "emissions_mtco2": 0.0,
            "share_of_emissions_pct": 0.03,
        },
        "carbon-intensity": {
            "emissions_intensity_gco2_per_kwh": 574.68,
        },
        "electricity-demand": {
            "demand_twh": 19.92,
        },
    }

    if records is None:
        records = [{**base_record, **extra_fields[dataset]}]

    return json.dumps(
        {
            "stats": {},
            "data": records,
        }
    ).encode()


def test_transform_weather_returns_expected_schema_and_rows(transformer):
    payloads = {
        location.location_id: weather_payload(location)
        for location in transformer.locations_config.locations
    }

    result = transformer.transform_weather(payloads)

    assert isinstance(result, SilverDatasetResult)
    assert result.dataset_name == "weather_daily"
    assert result.row_count == 8
    assert result.natural_key == ("location_id", "observation_date")
    assert result.dataframe.schema == SILVER_SCHEMAS["weather_daily"]
    assert result.dataframe["location_id"].n_unique() == 4


def test_transform_weather_preserves_metadata_and_nulls(transformer):
    location = transformer.locations_config.locations[0]
    payloads = {
        item.location_id: weather_payload(item)
        for item in transformer.locations_config.locations
    }

    result = transformer.transform_weather(payloads)
    dataframe = result.dataframe.filter(
        pl.col("location_id") == location.location_id
    )

    assert dataframe["city"].unique().to_list() == [location.city]
    assert dataframe["country"].unique().to_list() == [location.country]
    assert dataframe["entity_code"].unique().to_list() == [
        location.entity_code
    ]
    assert dataframe["timezone"].unique().to_list() == [
        location.timezone
    ]
    assert dataframe["requested_latitude"][0] == location.latitude
    assert dataframe["requested_longitude"][0] == location.longitude
    assert dataframe["temperature_2m_mean"].to_list() == [25.0, None]
    assert dataframe.schema["observation_date"] == pl.Date
    assert dataframe.schema["weather_code"] == pl.Int64


def test_transform_weather_sorts_by_natural_key(transformer):
    payloads = {
        location.location_id: weather_payload(
            location,
            dates=["2023-01-02", "2023-01-01"],
        )
        for location in transformer.locations_config.locations
    }

    result = transformer.transform_weather(payloads)

    for location_id in result.dataframe["location_id"].unique():
        dates = (
            result.dataframe
            .filter(pl.col("location_id") == location_id)
            ["observation_date"]
            .to_list()
        )
        assert dates == [date(2023, 1, 1), date(2023, 1, 2)]


def test_transform_weather_rejects_missing_location_payload(transformer):
    payloads = {
        location.location_id: weather_payload(location)
        for location in transformer.locations_config.locations[:-1]
    }

    with pytest.raises(SilverTransformerError, match="missing="):
        transformer.transform_weather(payloads)


def test_transform_weather_rejects_unexpected_location_payload(transformer):
    payloads = {
        location.location_id: weather_payload(location)
        for location in transformer.locations_config.locations
    }
    payloads["unknown"] = b"{}"

    with pytest.raises(SilverTransformerError, match="extra="):
        transformer.transform_weather(payloads)


def test_transform_weather_rejects_invalid_json(transformer):
    payloads = {
        location.location_id: weather_payload(location)
        for location in transformer.locations_config.locations
    }
    payloads["bangkok"] = b"not-json"

    with pytest.raises(
        SilverTransformerError,
        match="Unable to transform Open-Meteo",
    ):
        transformer.transform_weather(payloads)


def test_transform_ember_returns_all_four_datasets(transformer):
    payloads = {
        dataset: ember_payload(dataset)
        for dataset in (
            "electricity-generation",
            "power-sector-emissions",
            "carbon-intensity",
            "electricity-demand",
        )
    }

    result = transformer.transform_ember(
        payloads=payloads,
        run_id="test-run-001",
    )

    assert isinstance(result, SilverRunResult)
    assert result.run_id == "test-run-001"
    assert set(result.datasets) == {
        "electricity_generation",
        "power_sector_emissions",
        "carbon_intensity",
        "electricity_demand",
    }
    assert result.total_rows == 4

    for dataset_name, dataset_result in result.datasets.items():
        assert dataset_result.dataframe.schema == SILVER_SCHEMAS[
            dataset_name
        ]
        assert dataset_result.natural_key == NATURAL_KEYS[dataset_name]
        assert dataset_result.row_count == 1


@pytest.mark.parametrize(
    ("source_name", "silver_name"),
    [
        ("electricity-generation", "electricity_generation"),
        ("power-sector-emissions", "power_sector_emissions"),
        ("carbon-intensity", "carbon_intensity"),
        ("electricity-demand", "electricity_demand"),
    ],
)
def test_transform_ember_preserves_metric_values(
    transformer,
    source_name,
    silver_name,
):
    result = transformer.transform_ember(
        payloads={source_name: ember_payload(source_name)},
        run_id="test-run-001",
    )

    dataframe = result.datasets[silver_name].dataframe

    metric_columns = {
        "electricity_generation": "generation_twh",
        "power_sector_emissions": "emissions_mtco2",
        "carbon_intensity": "emissions_intensity_gco2_per_kwh",
        "electricity_demand": "demand_twh",
    }

    assert dataframe.height == 1
    assert dataframe["entity_code"].to_list() == ["AUS"]
    assert dataframe[metric_columns[silver_name]][0] in {
        0.02,
        0.0,
        574.68,
        19.92,
    }


def test_transform_ember_rejects_duplicate_natural_keys(transformer):
    record = {
        "entity": "Australia",
        "entity_code": "AUS",
        "is_aggregate_entity": False,
        "date": "2023-01-01",
        "emissions_intensity_gco2_per_kwh": 574.68,
    }

    payloads = {
        "carbon-intensity": ember_payload(
            "carbon-intensity",
            records=[record, record],
        )
    }

    with pytest.raises(
        SilverTransformerError,
        match="Duplicate natural keys",
    ):
        transformer.transform_ember(payloads, "test-run-001")


def test_transform_ember_rejects_invalid_json(transformer):
    with pytest.raises(
        SilverTransformerError,
        match="Unable to transform Ember",
    ):
        transformer.transform_ember(
            {"electricity-generation": b"not-json"},
            "test-run-001",
        )


def test_transform_ember_rejects_empty_payloads(transformer):
    with pytest.raises(
        SilverTransformerError,
        match="At least one Ember payload",
    ):
        transformer.transform_ember({}, "test-run-001")


def test_transform_ember_rejects_empty_run_id(transformer):
    with pytest.raises(
        SilverTransformerError,
        match="run_id must not be empty",
    ):
        transformer.transform_ember(
            {"electricity-generation": ember_payload(
                "electricity-generation"
            )},
            " ",
        )


def test_transformer_trims_string_values():
    dataframe = pl.DataFrame(
        {
            "entity": [" Australia "],
            "entity_code": [" AUS "],
            "is_aggregate_entity": [False],
            "date": [date(2023, 1, 1)],
            "emissions_intensity_gco2_per_kwh": [574.68],
        }
    )

    result = SilverTransformer._build_dataset_result(
        dataset_name="carbon_intensity",
        dataframe=dataframe,
    )

    assert result.dataframe["entity"].to_list() == ["Australia"]
    assert result.dataframe["entity_code"].to_list() == ["AUS"]


def test_transformer_rejects_empty_string_values():
    dataframe = pl.DataFrame(
        {
            "entity": ["   "],
            "entity_code": ["AUS"],
            "is_aggregate_entity": [False],
            "date": [date(2023, 1, 1)],
            "emissions_intensity_gco2_per_kwh": [574.68],
        }
    )

    with pytest.raises(
        SilverTransformerError,
        match="Null or empty string",
    ):
        SilverTransformer._build_dataset_result(
            dataset_name="carbon_intensity",
            dataframe=dataframe,
        )
