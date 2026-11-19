from datetime import date

import polars as pl

from gridpulse.ingestion.open_meteo.models import (
    OpenMeteoDailyResponse,
    OpenMeteoResponse,
    WeatherIngestionResult,
    WeatherLocationMetadata,
)
from gridpulse.ingestion.open_meteo.transformer import (
    transform_weather_response,
)


def build_result():
    location = WeatherLocationMetadata(
        location_id="bangkok",
        city="Bangkok",
        country="Thailand",
        entity_code="THA",
        timezone="Asia/Bangkok",
        requested_latitude=13.7563,
        requested_longitude=100.5018,
    )

    daily = OpenMeteoDailyResponse(
        time=[
            date(2023, 1, 1),
            date(2023, 1, 2),
        ],
        temperature_2m_mean=[25.0, None],
        temperature_2m_max=[30.0, 31.0],
        temperature_2m_min=[22.0, 23.0],
        relative_humidity_2m_mean=[80.0, 78.0],
        precipitation_sum=[0.0, 1.2],
        wind_speed_10m_max=[12.0, 14.0],
        shortwave_radiation_sum=[18.0, 19.0],
        weather_code=[1, 2],
    )

    response = OpenMeteoResponse(
        latitude=13.743409,
        longitude=100.495865,
        generationtime_ms=0.2,
        utc_offset_seconds=25200,
        timezone="Asia/Bangkok",
        timezone_abbreviation="GMT+7",
        elevation=4.0,
        daily_units={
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
        daily=daily,
    )

    return WeatherIngestionResult(
        location=location,
        response=response,
    )


def test_transformer_returns_expected_shape_and_columns():
    df = transform_weather_response(build_result())

    assert df.shape == (2, 19)
    assert "location_id" in df.columns
    assert "observation_date" in df.columns
    assert "weather_code" in df.columns


def test_transformer_preserves_location_metadata():
    df = transform_weather_response(build_result())

    assert df["location_id"].unique().to_list() == ["bangkok"]
    assert df["city"].unique().to_list() == ["Bangkok"]
    assert df["country"].unique().to_list() == ["Thailand"]
    assert df["entity_code"].unique().to_list() == ["THA"]
    assert df["timezone"].unique().to_list() == ["Asia/Bangkok"]


def test_transformer_preserves_requested_and_actual_coordinates():
    df = transform_weather_response(build_result())

    assert df["requested_latitude"][0] == 13.7563
    assert df["requested_longitude"][0] == 100.5018
    assert df["latitude"][0] == 13.743409
    assert df["longitude"][0] == 100.495865
    assert df["elevation"][0] == 4.0


def test_transformer_preserves_date_and_weather_code_types():
    df = transform_weather_response(build_result())

    assert df.schema["observation_date"] == pl.Date
    assert df.schema["weather_code"].is_integer()


def test_transformer_preserves_null_measurements():
    df = transform_weather_response(build_result())

    assert df["temperature_2m_mean"].to_list() == [25.0, None]
