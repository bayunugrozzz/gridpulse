from datetime import date

import pytest
from pydantic import ValidationError

from gridpulse.config.models import (
    AnalysisConfig,
    ArchitectureConfig,
    LocationConfig,
    LocationsConfig,
    ProjectMetadata,
)


def valid_location(**overrides):
    data = {
        "location_id": "bangkok",
        "city": "Bangkok",
        "country": "Thailand",
        "entity_code": "THA",
        "timezone": "Asia/Bangkok",
        "latitude": 13.7563,
        "longitude": 100.5018,
    }
    data.update(overrides)
    return data


def test_analysis_config_accepts_valid_date_range():
    config = AnalysisConfig(
        start_date=date(2023, 1, 1),
        end_date=date(2025, 12, 31),
    )

    assert config.start_date == date(2023, 1, 1)
    assert config.end_date == date(2025, 12, 31)


def test_analysis_config_rejects_invalid_date_range():
    with pytest.raises(ValidationError):
        AnalysisConfig(
            start_date=date(2025, 12, 31),
            end_date=date(2023, 1, 1),
        )


def test_architecture_config_requires_ordered_layers():
    config = ArchitectureConfig(layers=["bronze", "silver", "gold"])

    assert config.layers == ["bronze", "silver", "gold"]


def test_architecture_config_rejects_invalid_layers():
    with pytest.raises(ValidationError):
        ArchitectureConfig(layers=["bronze", "gold", "silver"])


def test_location_config_accepts_valid_location():
    location = LocationConfig(**valid_location())

    assert location.location_id == "bangkok"
    assert location.entity_code == "THA"


@pytest.mark.parametrize(
    "latitude",
    [-90.1, 90.1],
)
def test_location_config_rejects_invalid_latitude(latitude):
    with pytest.raises(ValidationError):
        LocationConfig(**valid_location(latitude=latitude))


@pytest.mark.parametrize(
    "longitude",
    [-180.1, 180.1],
)
def test_location_config_rejects_invalid_longitude(longitude):
    with pytest.raises(ValidationError):
        LocationConfig(**valid_location(longitude=longitude))


def test_location_config_rejects_invalid_timezone():
    with pytest.raises(ValidationError):
        LocationConfig(**valid_location(timezone="Invalid/Timezone"))


def test_location_config_rejects_invalid_entity_code():
    with pytest.raises(ValidationError):
        LocationConfig(**valid_location(entity_code="TH"))


def test_locations_config_accepts_unique_locations():
    config = LocationsConfig(
        locations=[
            valid_location(),
            valid_location(
                location_id="manila",
                city="Manila",
                country="Philippines",
                entity_code="PHL",
                timezone="Asia/Manila",
                latitude=14.5995,
                longitude=120.9842,
            ),
        ]
    )

    assert len(config.locations) == 2


def test_locations_config_rejects_duplicate_location_id():
    with pytest.raises(ValidationError):
        LocationsConfig(
            locations=[
                valid_location(),
                valid_location(entity_code="PHL"),
            ]
        )


def test_locations_config_rejects_duplicate_entity_code():
    with pytest.raises(ValidationError):
        LocationsConfig(
            locations=[
                valid_location(),
                valid_location(
                    location_id="manila",
                    city="Manila",
                    country="Philippines",
                    timezone="Asia/Manila",
                    latitude=14.5995,
                    longitude=120.9842,
                ),
            ]
        )


def test_project_metadata_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        ProjectMetadata(
            name="gridpulse",
            version="0.1.0",
            environment="development",
            unknown_field="unexpected",
        )
