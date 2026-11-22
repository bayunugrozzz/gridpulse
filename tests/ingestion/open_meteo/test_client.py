from datetime import date

import httpx
import pytest

from gridpulse.config import load_sources_config
from gridpulse.ingestion.open_meteo.client import (
    OpenMeteoAPIError,
    OpenMeteoClient,
)


@pytest.fixture
def source_config():
    return load_sources_config().sources.open_meteo


def build_valid_payload():
    dates = [
        date(2023, 1, 1),
        date(2023, 1, 2),
    ]

    return {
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
        "daily": {
            "time": [item.isoformat() for item in dates],
            "temperature_2m_mean": [25.0, 26.0],
            "temperature_2m_max": [30.0, 31.0],
            "temperature_2m_min": [22.0, 23.0],
            "relative_humidity_2m_mean": [80.0, 78.0],
            "precipitation_sum": [0.0, 1.2],
            "wind_speed_10m_max": [12.0, 14.0],
            "shortwave_radiation_sum": [18.0, 19.0],
            "weather_code": [1, 2],
        },
    }


def test_fetch_returns_valid_response(source_config):
    def handler(request):
        return httpx.Response(200, json=build_valid_payload())

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with OpenMeteoClient(source_config, http_client) as client:
            response = client.fetch({"latitude": 13.74})

    assert response.timezone == "Asia/Bangkok"
    assert response.daily.time == [
        date(2023, 1, 1),
        date(2023, 1, 2),
    ]


def test_fetch_retries_after_rate_limit(source_config):
    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1

        if attempts == 1:
            return httpx.Response(429)

        return httpx.Response(200, json=build_valid_payload())

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with OpenMeteoClient(source_config, http_client) as client:
            response = client.fetch({"latitude": 13.74})

    assert attempts == 2
    assert response.timezone == "Asia/Bangkok"


def test_fetch_retries_after_server_error(source_config):
    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1

        if attempts == 1:
            return httpx.Response(500)

        return httpx.Response(200, json=build_valid_payload())

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with OpenMeteoClient(source_config, http_client) as client:
            response = client.fetch({"latitude": 13.74})

    assert attempts == 2
    assert response.timezone == "Asia/Bangkok"


def test_fetch_retries_after_timeout(source_config):
    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1

        if attempts == 1:
            raise httpx.ReadTimeout("Request timed out")

        return httpx.Response(200, json=build_valid_payload())

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with OpenMeteoClient(source_config, http_client) as client:
            response = client.fetch({"latitude": 13.74})

    assert attempts == 2
    assert response.timezone == "Asia/Bangkok"


def test_fetch_does_not_retry_client_error(source_config):
    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1
        return httpx.Response(400)

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with OpenMeteoClient(source_config, http_client) as client:
            with pytest.raises(
                OpenMeteoAPIError,
                match="HTTP 400",
            ):
                client.fetch({"latitude": 13.74})

    assert attempts == 1


def test_fetch_rejects_invalid_json(source_config):
    def handler(request):
        return httpx.Response(
            200,
            content=b"not-json",
            headers={"Content-Type": "application/json"},
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with OpenMeteoClient(source_config, http_client) as client:
            with pytest.raises(
                OpenMeteoAPIError,
                match="invalid JSON",
            ):
                client.fetch({"latitude": 13.74})


def test_fetch_rejects_invalid_response_schema(source_config):
    def handler(request):
        return httpx.Response(
            200,
            json={"latitude": 13.74},
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with OpenMeteoClient(source_config, http_client) as client:
            with pytest.raises(
                OpenMeteoAPIError,
                match="response validation failed",
            ):
                client.fetch({"latitude": 13.74})


def test_fetch_with_payload_returns_original_response_bytes(source_config):
    raw_payload = (
        b'{\n'
        b'  "latitude": 13.74,\n'
        b'  "longitude": 100.49,\n'
        b'  "generationtime_ms": 0.2,\n'
        b'  "utc_offset_seconds": 25200,\n'
        b'  "timezone": "Asia/Bangkok",\n'
        b'  "timezone_abbreviation": "GMT+7",\n'
        b'  "elevation": 4.0,\n'
        b'  "daily_units": {\n'
        b'    "time": "iso8601",\n'
        b'    "temperature_2m_mean": "\\u00b0C",\n'
        b'    "temperature_2m_max": "\\u00b0C",\n'
        b'    "temperature_2m_min": "\\u00b0C",\n'
        b'    "relative_humidity_2m_mean": "%",\n'
        b'    "precipitation_sum": "mm",\n'
        b'    "wind_speed_10m_max": "km/h",\n'
        b'    "shortwave_radiation_sum": "MJ/m\\u00b2",\n'
        b'    "weather_code": "wmo code"\n'
        b'  },\n'
        b'  "daily": {\n'
        b'    "time": ["2023-01-01", "2023-01-02"],\n'
        b'    "temperature_2m_mean": [25.0, 26.0],\n'
        b'    "temperature_2m_max": [30.0, 31.0],\n'
        b'    "temperature_2m_min": [22.0, 23.0],\n'
        b'    "relative_humidity_2m_mean": [80.0, 78.0],\n'
        b'    "precipitation_sum": [0.0, 1.2],\n'
        b'    "wind_speed_10m_max": [12.0, 14.0],\n'
        b'    "shortwave_radiation_sum": [18.0, 19.0],\n'
        b'    "weather_code": [1, 2]\n'
        b'  }\n'
        b'}'
    )

    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1

        return httpx.Response(
            200,
            content=raw_payload,
            headers={"Content-Type": "application/json"},
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with OpenMeteoClient(source_config, http_client) as client:
            response, payload = client.fetch_with_payload(
                {"latitude": 13.74}
            )

    assert response.timezone == "Asia/Bangkok"
    assert payload == raw_payload
    assert attempts == 1