from unittest.mock import Mock

import pytest

from gridpulse.config.models import LocationConfig, LocationsConfig
from gridpulse.silver.reader import SilverReader, SilverReaderError
from gridpulse.storage.minio_client import MinIOStorageError


@pytest.fixture
def locations_config():
    return LocationsConfig(
        locations=[
            LocationConfig(
                location_id="bangkok",
                city="Bangkok",
                country="Thailand",
                entity_code="THA",
                timezone="Asia/Bangkok",
                latitude=13.7563,
                longitude=100.5018,
            ),
            LocationConfig(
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


@pytest.fixture
def storage_client():
    client = Mock()

    client.list_objects.side_effect = lambda prefix: [
        (
            f"{prefix}"
            "ingestion_date=2026-11-21/old-run.json"
        ),
        (
            f"{prefix}"
            "ingestion_date=2026-11-22/current-run.json"
        ),
    ]

    client.get_object_metadata.side_effect = (
        lambda object_key: {
            "run-id": (
                "old-run"
                if "old-run.json" in object_key
                else "current-run"
            )
        }
    )

    client.download_object.return_value = b'{"data":[]}'

    return client

@pytest.fixture
def reader(locations_config, storage_client):
    return SilverReader(
        locations_config=locations_config,
        ember_datasets=[
            "electricity-generation",
            "power-sector-emissions",
        ],
        storage_client=storage_client,
    )


def test_read_weather_returns_payload_for_each_location(reader):
    result = reader.read_weather("current-run")

    assert result == {
        "bangkok": b'{"data":[]}',
        "manila": b'{"data":[]}',
    }
    assert reader.storage_client.download_object.call_count == 2


def test_read_ember_returns_payload_for_each_dataset(reader):
    result = reader.read_ember("current-run")

    assert result == {
        "electricity-generation": b'{"data":[]}',
        "power-sector-emissions": b'{"data":[]}',
    }
    assert reader.storage_client.download_object.call_count == 2


def test_read_payload_rejects_missing_object(reader, storage_client):
    storage_client.get_object_metadata.side_effect = [
        {"run-id": "old-run"},
        {"run-id": "another-run"},
    ]

    with pytest.raises(SilverReaderError, match="exactly one"):
        reader.read_weather("current-run")


def test_read_payload_rejects_duplicate_objects(reader, storage_client):
    storage_client.list_objects.return_value = [
        "weather/object-1.json",
        "weather/object-2.json",
    ]
    storage_client.get_object_metadata.side_effect = [
        {"run-id": "current-run"},
        {"run-id": "current-run"},
    ]

    with pytest.raises(SilverReaderError, match="exactly one"):
        reader.read_weather("current-run")


def test_read_payload_rejects_empty_object(reader, storage_client):
    storage_client.download_object.return_value = b""

    with pytest.raises(SilverReaderError, match="empty"):
        reader.read_weather("current-run")


def test_read_payload_wraps_storage_error(reader, storage_client):
    storage_client.list_objects.side_effect = MinIOStorageError(
        "Storage unavailable"
    )

    with pytest.raises(SilverReaderError, match="Unable to read Bronze"):
        reader.read_weather("current-run")
