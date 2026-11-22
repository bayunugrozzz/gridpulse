import json
from datetime import date, timedelta

import httpx

from gridpulse.config import (
    load_locations_config,
    load_project_config,
    load_sources_config,
)
from gridpulse.ingestion.open_meteo.service import (
    ingest_weather,
    ingest_weather_with_payload,
)


def build_daily_dates(start_date: date, end_date: date) -> list[date]:
    total_days = (end_date - start_date).days + 1

    return [start_date + timedelta(days=offset) for offset in range(total_days)]


def build_api_response(request: httpx.Request) -> dict:
    params = request.url.params

    start_date = date.fromisoformat(params["start_date"])
    end_date = date.fromisoformat(params["end_date"])
    dates = build_daily_dates(start_date, end_date)

    daily_variables = params["daily"].split(",")

    daily = {
        "time": [item.isoformat() for item in dates],
    }

    for variable in daily_variables:
        if variable == "weather_code":
            daily[variable] = [1] * len(dates)
        else:
            daily[variable] = [25.0] * len(dates)

    daily_units = {
        "time": "iso8601",
        "temperature_2m_mean": "°C",
        "temperature_2m_max": "°C",
        "temperature_2m_min": "°C",
        "relative_humidity_2m_mean": "%",
        "precipitation_sum": "mm",
        "wind_speed_10m_max": "km/h",
        "shortwave_radiation_sum": "MJ/m²",
        "weather_code": "wmo code",
    }

    return {
        "latitude": float(params["latitude"]),
        "longitude": float(params["longitude"]),
        "generationtime_ms": 0.2,
        "utc_offset_seconds": 0,
        "timezone": params["timezone"],
        "timezone_abbreviation": "GMT",
        "elevation": 10.0,
        "daily_units": daily_units,
        "daily": daily,
    }


def test_ingest_weather_integrates_all_locations():
    project_config = load_project_config()
    locations_config = load_locations_config()
    sources_config = load_sources_config()

    captured_requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)

        return httpx.Response(
            status_code=200,
            json=build_api_response(request),
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        df = ingest_weather(
            project_config=project_config,
            locations_config=locations_config,
            source_config=sources_config.sources.open_meteo,
            http_client=http_client,
        )

    expected_dates = build_daily_dates(
        project_config.analysis.start_date,
        project_config.analysis.end_date,
    )

    expected_rows = len(locations_config.locations) * len(expected_dates)

    assert len(captured_requests) == len(locations_config.locations)
    assert df.shape == (expected_rows, 19)

    assert set(df["location_id"].unique().to_list()) == {
        location.location_id for location in locations_config.locations
    }

    assert df["observation_date"].min() == expected_dates[0]
    assert df["observation_date"].max() == expected_dates[-1]

    assert (
        df.group_by(["location_id", "observation_date"])
        .len()
        .filter(df.group_by(["location_id", "observation_date"]).len()["len"] > 1)
        .height
        == 0
    )

    for request in captured_requests:
        params = request.url.params

        matching_location = next(
            location
            for location in locations_config.locations
            if location.latitude == float(params["latitude"])
            and location.longitude == float(params["longitude"])
        )

        assert params["timezone"] == matching_location.timezone
        assert params["start_date"] == project_config.analysis.start_date.isoformat()
        assert params["end_date"] == project_config.analysis.end_date.isoformat()


def test_ingest_weather_with_payload_returns_raw_payloads():
    project_config = load_project_config()
    locations_config = load_locations_config()
    sources_config = load_sources_config()

    captured_requests = []
    expected_payloads = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)

        payload = build_api_response(request)
        response = httpx.Response(
            status_code=200,
            json=payload,
        )

        matching_location = next(
            location
            for location in locations_config.locations
            if location.latitude == float(request.url.params["latitude"])
            and location.longitude == float(request.url.params["longitude"])
        )

        expected_payloads[matching_location.location_id] = response.content

        return response

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        df, raw_payloads = ingest_weather_with_payload(
            project_config=project_config,
            locations_config=locations_config,
            source_config=sources_config.sources.open_meteo,
            http_client=http_client,
        )

    assert len(captured_requests) == len(locations_config.locations)
    assert df.height > 0

    assert set(raw_payloads) == {
        location.location_id for location in locations_config.locations
    }

    assert raw_payloads == expected_payloads

    for location_id, raw_payload in raw_payloads.items():
        payload = json.loads(raw_payload)

        assert payload["timezone"] == next(
            location.timezone
            for location in locations_config.locations
            if location.location_id == location_id
        )

        assert len(payload["daily"]["time"]) > 0
