from typing import Any

import boto3
from botocore.client import BaseClient
from botocore.config import Config
from botocore.exceptions import ClientError

from gridpulse.config import get_settings


class MinIOStorageError(Exception):
    pass


class ObjectAlreadyExistsError(MinIOStorageError):
    pass


class MinIOClient:
    def __init__(self, client: BaseClient | None = None) -> None:
        settings = get_settings()
        self.bucket = settings.minio_bucket_bronze
        self.client = client or boto3.client(
            "s3",
            endpoint_url=str(settings.minio_endpoint).rstrip("/"),
            aws_access_key_id=settings.minio_access_key,
            aws_secret_access_key=settings.minio_secret_key.get_secret_value(),
            config=Config(signature_version="s3v4"),
        )

    def ensure_bucket(self) -> None:
        try:
            self.client.head_bucket(Bucket=self.bucket)
        except ClientError as exc:
            error_code = exc.response.get("Error", {}).get("Code")
            if error_code not in {"404", "NoSuchBucket", "NotFound"}:
                raise MinIOStorageError(
                    f"Unable to inspect Bronze bucket: {error_code}"
                ) from exc
            try:
                self.client.create_bucket(Bucket=self.bucket)
            except ClientError as create_exc:
                raise MinIOStorageError(
                    "Unable to create Bronze bucket"
                ) from create_exc

    def upload_object(
        self,
        object_key: str,
        body: bytes,
        content_type: str,
        metadata: dict[str, str],
    ) -> dict[str, Any]:
        try:
            response = self.client.put_object(
                Bucket=self.bucket,
                Key=object_key,
                Body=body,
                ContentType=content_type,
                Metadata=metadata,
                IfNoneMatch="*",
            )
        except ClientError as exc:
            error_code = exc.response.get("Error", {}).get("Code")
            status_code = exc.response.get("ResponseMetadata", {}).get(
                "HTTPStatusCode"
            )
            if error_code in {"PreconditionFailed", "412"} or status_code == 412:
                raise ObjectAlreadyExistsError(
                    f"Bronze object already exists: {object_key}"
                ) from exc
            raise MinIOStorageError(
                "Unable to upload Bronze object"
            ) from exc

        return {
            "bucket": self.bucket,
            "object_key": object_key,
            "etag": response.get("ETag", "").strip('"'),
            "size_bytes": len(body),
            "content_type": content_type,
        }

    def download_object(self, object_key: str) -> bytes:
        try:
            response = self.client.get_object(
                Bucket=self.bucket,
                Key=object_key,
            )
            body = response["Body"]
            try:
                return body.read()
            finally:
                body.close()
        except ClientError as exc:
            raise MinIOStorageError(
                "Unable to download Bronze object"
            ) from exc

    def list_objects(self, prefix: str) -> list[str]:
        try:
            paginator = self.client.get_paginator("list_objects_v2")
            object_keys = []

            for page in paginator.paginate(
                Bucket=self.bucket,
                Prefix=prefix,
            ):
                object_keys.extend(
                    item["Key"] for item in page.get("Contents", [])
                )

            return object_keys
        except ClientError as exc:
            raise MinIOStorageError(
                "Unable to list Bronze objects"
            ) from exc

    def get_object_metadata(self, object_key: str) -> dict[str, str]:
        try:
            response = self.client.head_object(
                Bucket=self.bucket,
                Key=object_key,
            )
            return response.get("Metadata", {})
        except ClientError as exc:
            raise MinIOStorageError(
                "Unable to inspect Bronze object metadata"
            ) from exc