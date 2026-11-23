from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError

from gridpulse.storage.minio_client import (
    MinIOClient,
    MinIOStorageError,
)

from botocore.exceptions import ClientError

@pytest.fixture
def s3_client():
    return MagicMock()


@pytest.fixture
def minio_client(s3_client):
    return MinIOClient(client=s3_client)


def test_download_object_returns_original_bytes(
    minio_client,
    s3_client,
):
    payload = b'{"data":[1,2,3]}'
    body = MagicMock()
    body.read.return_value = payload

    s3_client.get_object.return_value = {"Body": body}

    result = minio_client.download_object("test/data.json")

    assert result == payload
    s3_client.get_object.assert_called_once_with(
        Bucket=minio_client.bucket,
        Key="test/data.json",
    )
    body.read.assert_called_once()
    body.close.assert_called_once()


def test_download_object_closes_body_when_read_fails(
    minio_client,
    s3_client,
):
    body = MagicMock()
    body.read.side_effect = OSError("Read failed")
    s3_client.get_object.return_value = {"Body": body}

    with pytest.raises(OSError, match="Read failed"):
        minio_client.download_object("test/data.json")

    body.close.assert_called_once()


def test_download_object_wraps_client_error(
    minio_client,
    s3_client,
):
    s3_client.get_object.side_effect = ClientError(
        {
            "Error": {"Code": "NoSuchKey"},
            "ResponseMetadata": {"HTTPStatusCode": 404},
        },
        "GetObject",
    )

    with pytest.raises(
        MinIOStorageError,
        match="Unable to download Bronze object",
    ):
        minio_client.download_object("missing.json")


def test_list_objects_returns_all_pages(
    minio_client,
    s3_client,
):
    paginator = MagicMock()
    paginator.paginate.return_value = [
        {"Contents": [{"Key": "weather/part-1.json"}]},
        {
            "Contents": [
                {"Key": "weather/part-2.json"},
                {"Key": "weather/part-3.json"},
            ]
        },
    ]
    s3_client.get_paginator.return_value = paginator

    result = minio_client.list_objects("weather/")

    assert result == [
        "weather/part-1.json",
        "weather/part-2.json",
        "weather/part-3.json",
    ]
    s3_client.get_paginator.assert_called_once_with("list_objects_v2")
    paginator.paginate.assert_called_once_with(
        Bucket=minio_client.bucket,
        Prefix="weather/",
    )


def test_list_objects_returns_empty_list_when_prefix_has_no_objects(
    minio_client,
    s3_client,
):
    paginator = MagicMock()
    paginator.paginate.return_value = [{}]
    s3_client.get_paginator.return_value = paginator

    result = minio_client.list_objects("missing/")

    assert result == []


def test_list_objects_wraps_client_error(
    minio_client,
    s3_client,
):
    s3_client.get_paginator.side_effect = ClientError(
        {
            "Error": {"Code": "AccessDenied"},
            "ResponseMetadata": {"HTTPStatusCode": 403},
        },
        "ListObjectsV2",
    )

    with pytest.raises(
        MinIOStorageError,
        match="Unable to list Bronze objects",
    ):
        minio_client.list_objects("weather/")

def test_get_object_metadata_returns_metadata(
    minio_client,
    s3_client,
):
    metadata = {
        "source": "open_meteo",
        "dataset": "daily",
        "run-id": "test-run-001",
    }
    s3_client.head_object.return_value = {"Metadata": metadata}

    result = minio_client.get_object_metadata("weather/data.json")

    assert result == metadata
    s3_client.head_object.assert_called_once_with(
        Bucket=minio_client.bucket,
        Key="weather/data.json",
    )


def test_get_object_metadata_wraps_client_error(
    minio_client,
    s3_client,
):
    s3_client.head_object.side_effect = ClientError(
        {
            "Error": {"Code": "NoSuchKey"},
            "ResponseMetadata": {"HTTPStatusCode": 404},
        },
        "HeadObject",
    )

    with pytest.raises(
        MinIOStorageError,
        match="Unable to inspect Bronze object metadata",
    ):
        minio_client.get_object_metadata("missing.json")
