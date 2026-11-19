from datetime import date

import pytest
from pydantic import ValidationError

from gridpulse.ingestion.open_meteo.models import (
    OpenMeteoDailyResponse,
    OpenMeteoResponse,
)


def build_daily_response(**overrides):
    payload = {
        "time": [date(2023, 1, 1), date(2023, 1, 2)],
        "temperature_2m_mean": [25.0, 26.0],
        "temperature_2m_max": [30.0, 31.0],
        "temperature_2m_min": [22.0, 23.0],
        "relative_humidity_2m_mean": [80.0, 78.0],
        "precipitation_sum": [0.0, 1.2],
        "wind_speed_10m_max": [12.0, 14.0],
        "shortwave_radiation_sum": [18.0, 19.0],
        "weather_code": [1, 2],
    }
    payload.update(overrides)
    return payload


def build_response(**overrides):
    payload = {
        "latitude": 13.74,
        "longitude": 100.49,
        "generationtime_ms": 0.2,
        "utc_offset_seconds": 25200,
        "timezone": "Asia/Bangkok",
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
        "daily": build_daily_response(),
    }
    payload.update(overrides)
    return payload


def test_daily_response_accepts_valid_payload():
    response = OpenMeteoDailyResponse.model_validate(build_daily_response())

    assert len(response.time) == 2
    assert response.weather_code == [1, 2]


def test_daily_response_rejects_duplicate_dates():
    payload = build_daily_response(time=[date(2023, 1, 1), date(2023, 1, 1)])

    with pytest.raises(ValidationError, match="duplicate dates"):
        OpenMeteoDailyResponse.model_validate(payload)


def test_daily_response_rejects_mismatched_array_lengths():
    payload = build_daily_response(temperature_2m_mean=[25.0])

    with pytest.raises(ValidationError, match="expected 2"):
        OpenMeteoDailyResponse.model_validate(payload)


def test_daily_response_accepts_null_measurements():
    payload = build_daily_response(temperature_2m_mean=[None, 26.0])

    response = OpenMeteoDailyResponse.model_validate(payload)

    assert response.temperature_2m_mean == [None, 26.0]


def test_response_accepts_valid_payload():
    response = OpenMeteoResponse.model_validate(build_response())

    assert response.timezone == "Asia/Bangkok"
    assert response.daily.time[0] == date(2023, 1, 1)


def test_response_rejects_invalid_latitude():
    payload = build_response(latitude=91.0)

    with pytest.raises(ValidationError):
        OpenMeteoResponse.model_validate(payload)


def test_response_rejects_missing_daily_units():
    payload = build_response(daily_units={"time": "iso8601"})

    with pytest.raises(ValidationError, match="Missing daily units"):
        OpenMeteoResponse.model_validate(payload)
