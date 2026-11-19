from gridpulse.config import (
    load_locations_config,
    load_project_config,
    load_sources_config,
)
from gridpulse.ingestion.open_meteo.request import build_request_params


def test_build_request_params_contains_expected_values():
    project_config = load_project_config()
    locations_config = load_locations_config()
    source_config = load_sources_config().sources.open_meteo

    location = locations_config.locations[0]

    params = build_request_params(
        source_config=source_config,
        project_config=project_config,
        location=location,
    )

    assert params["latitude"] == location.latitude
    assert params["longitude"] == location.longitude
    assert params["start_date"] == "2023-01-01"
    assert params["end_date"] == "2025-12-31"
    assert params["timezone"] == location.timezone


def test_build_request_params_uses_configured_daily_variables():
    project_config = load_project_config()
    locations_config = load_locations_config()
    source_config = load_sources_config().sources.open_meteo

    params = build_request_params(
        source_config=source_config,
        project_config=project_config,
        location=locations_config.locations[0],
    )

    assert params["daily"] == ",".join(source_config.daily_variables)


def test_build_request_params_uses_explicit_units():
    project_config = load_project_config()
    locations_config = load_locations_config()
    source_config = load_sources_config().sources.open_meteo

    params = build_request_params(
        source_config=source_config,
        project_config=project_config,
        location=locations_config.locations[0],
    )

    assert params["temperature_unit"] == "celsius"
    assert params["wind_speed_unit"] == "kmh"
    assert params["precipitation_unit"] == "mm"


def test_build_request_params_respects_location_timezone():
    project_config = load_project_config()
    locations_config = load_locations_config()
    source_config = load_sources_config().sources.open_meteo

    for location in locations_config.locations:
        params = build_request_params(
            source_config=source_config,
            project_config=project_config,
            location=location,
        )

        assert params["timezone"] == location.timezone
