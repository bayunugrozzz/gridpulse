from datetime import UTC, datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from gridpulse.storage.bronze import (
    BronzeStorageError,
    BronzeStorageService,
)
from gridpulse.storage.minio_client import ObjectAlreadyExistsError


@pytest.fixture
def storage_client():
    
    client = Mock()
    client.bucket = "gridpulse-bronze"
    client.upload_object.side_effect = lambda **kwargs: {
        "bucket": client.bucket,
        "object_key": kwargs["object_key"],
        "etag": "test-etag",
        "size_bytes": len(kwargs["body"]),
        "content_type": kwargs["content_type"],
    }
    return client


@pytest.fixture
def bronze_service(storage_client):
    return BronzeStorageService(storage_client=storage_client)


def test_store_weather_uploads_one_object_per_location(
    bronze_service,
    storage_client,
):
    run_id = "test-run-001"
    ingested_at = datetime(2026, 11, 22, 3, 0, tzinfo=UTC)
    raw_payloads = {
        "bangkok": b'{"timezone":"Asia/Bangkok"}',
        "manila": b'{"timezone":"Asia/Manila"}',
    }

    results = bronze_service.store_weather(
        raw_payloads=raw_payloads,
        run_id=run_id,
        ingested_at=ingested_at,
    )

    assert len(results) == 2
    storage_client.ensure_bucket.assert_called_once()
    assert storage_client.upload_object.call_count == 2

    object_keys = [
        call.kwargs["object_key"]
        for call in storage_client.upload_object.call_args_list
    ]

    assert object_keys == [
        "open_meteo/daily/location_id=bangkok/"
        "ingestion_date=2026-11-22/test-run-001.json",
        "open_meteo/daily/location_id=manila/"
        "ingestion_date=2026-11-22/test-run-001.json",
    ]

    for result in results:
        assert result.bucket == "gridpulse-bronze"
        assert result.run_id == run_id
        assert result.ingested_at == ingested_at
        assert result.content_type == "application/json"


def test_store_ember_uploads_one_object_per_dataset(
    bronze_service,
    storage_client,
):
    run_id = "test-run-002"
    ingested_at = datetime(2026, 11, 22, 4, 0, tzinfo=UTC)
    raw_payloads = {
        "electricity-generation": b'{"data":[]}',
        "power-sector-emissions": b'{"data":[]}',
    }
    results = bronze_service.store_ember(
        raw_payloads=raw_payloads,
        run_id=run_id,
        ingested_at=ingested_at,
    )

    assert len(results) == 2
    storage_client.ensure_bucket.assert_called_once()
    assert storage_client.upload_object.call_count == 2

    object_keys = {
        call.kwargs["object_key"]
        for call in storage_client.upload_object.call_args_list
    }

    assert object_keys == {
        "ember/electricity-generation/"
        "ingestion_date=2026-11-22/test-run-002.json",
        "ember/power-sector-emissions/"
        "ingestion_date=2026-11-22/test-run-002.json",
    }


def test_upload_preserves_original_payload_and_metadata(
    bronze_service,
    storage_client,
):
    payload = b'{  "data" : [1, 2], "unicode": "\\u00e9" }'
    ingested_at = datetime(2026, 11, 22, 5, 0, tzinfo=UTC)

    bronze_service.store_weather(
        raw_payloads={"bangkok": payload},
        run_id="test-run-003",
        ingested_at=ingested_at,
    )

    upload_call = storage_client.upload_object.call_args
    assert upload_call.kwargs["body"] == payload
    assert upload_call.kwargs["content_type"] == "application/json"
    assert upload_call.kwargs["metadata"] == {
        "source": "open_meteo",
        "dataset": "daily",
        "run-id": "test-run-003",
        "ingested-at": ingested_at.isoformat(),
        "content-type": "application/json",
    }


def test_store_weather_normalizes_timestamp_to_utc(
    bronze_service,
    storage_client,
):
    local_timestamp = datetime(
        2026, 11, 22, 10, 0, tzinfo=timezone(timedelta(hours=7))
    )
    results = bronze_service.store_weather(
        raw_payloads={"bangkok": b'{"data":[]}'},
        run_id="test-run-004",
        ingested_at=local_timestamp,
    )

    assert results[0].ingested_at == datetime(
        2026, 11, 22, 3, 0, tzinfo=UTC
    )
    assert "ingestion_date=2026-11-22" in results[0].object_key


@pytest.mark.parametrize(
    "raw_payloads",
    [
        {},
        {"bangkok": b""},
        {"bangkok": "not-bytes"},
        {"bangkok": None},
    ],
)
def test_store_weather_rejects_invalid_payloads(
    bronze_service,
    storage_client,
    raw_payloads,
):
    with pytest.raises(BronzeStorageError):
        bronze_service.store_weather(
            raw_payloads=raw_payloads,
            run_id="test-run-005",
        )

    storage_client.ensure_bucket.assert_not_called()
    storage_client.upload_object.assert_not_called()


@pytest.mark.parametrize(
    "run_id",
    ["", "../invalid", "invalid/path", "invalid\\path"],
)
def test_store_weather_rejects_invalid_run_id(
    bronze_service,
    storage_client,
    run_id,
):
    with pytest.raises(BronzeStorageError, match="Invalid run ID"):
        bronze_service.store_weather(
            raw_payloads={"bangkok": b'{"data":[]}'},
            run_id=run_id,
        )

    storage_client.ensure_bucket.assert_not_called()


def test_store_weather_rejects_naive_timestamp(
    bronze_service,
    storage_client,
):
    with pytest.raises(
        BronzeStorageError,
        match="timezone-aware",
    ):
        bronze_service.store_weather(
            raw_payloads={"bangkok": b'{"data":[]}'},
            run_id="test-run-006",
            ingested_at=datetime(2026, 11, 22, 10, 0),
        )

    storage_client.ensure_bucket.assert_not_called()


def test_store_weather_propagates_existing_object_error(
    bronze_service,
    storage_client,
):
    storage_client.upload_object.side_effect = ObjectAlreadyExistsError(
        "Bronze object already exists"
    )

    with pytest.raises(ObjectAlreadyExistsError):
        bronze_service.store_weather(
            raw_payloads={"bangkok": b'{"data":[]}'},
            run_id="test-run-007",
        )

    storage_client.ensure_bucket.assert_called_once()
    storage_client.upload_object.assert_called_once()
