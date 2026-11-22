from datetime import UTC, datetime

from gridpulse.ingestion.ember.models import EmberDataset
from gridpulse.storage.minio_client import MinIOClient
from gridpulse.storage.models import StoredObject


class BronzeStorageError(Exception):
    pass


class BronzeStorageService:
    def __init__(self, storage_client: MinIOClient | None = None) -> None:
        self.storage_client = (
            storage_client if storage_client is not None else MinIOClient()
        )

    def store_weather(
        self,
        raw_payloads: dict[str, bytes],
        run_id: str,
        ingested_at: datetime | None = None,
    ) -> list[StoredObject]:
        self._validate_payloads(raw_payloads, run_id)

        timestamp = self._resolve_timestamp(ingested_at)
        ingestion_date = timestamp.date().isoformat()

        self.storage_client.ensure_bucket()

        stored_objects = []

        for location_id, payload in raw_payloads.items():
            object_key = (
                f"open_meteo/daily/"
                f"location_id={location_id}/"
                f"ingestion_date={ingestion_date}/"
                f"{run_id}.json"
            )

            stored_objects.append(
                self._store_payload(
                    object_key=object_key,
                    payload=payload,
                    source="open_meteo",
                    dataset="daily",
                    run_id=run_id,
                    ingested_at=timestamp,
                )
            )

        return stored_objects

    def store_ember(
        self,
        raw_payloads: dict[EmberDataset, bytes],
        run_id: str,
        ingested_at: datetime | None = None,
    ) -> list[StoredObject]:
        self._validate_payloads(raw_payloads, run_id)

        timestamp = self._resolve_timestamp(ingested_at)
        ingestion_date = timestamp.date().isoformat()

        self.storage_client.ensure_bucket()

        stored_objects = []

        for dataset, payload in raw_payloads.items():
            object_key = (
                f"ember/{dataset}/"
                f"ingestion_date={ingestion_date}/"
                f"{run_id}.json"
            )

            stored_objects.append(
                self._store_payload(
                    object_key=object_key,
                    payload=payload,
                    source="ember",
                    dataset=dataset,
                    run_id=run_id,
                    ingested_at=timestamp,
                )
            )

        return stored_objects

    def _store_payload(
        self,
        object_key: str,
        payload: bytes,
        source: str,
        dataset: str,
        run_id: str,
        ingested_at: datetime,
    ) -> StoredObject:
        metadata = {
            "source": source,
            "dataset": dataset,
            "run-id": run_id,
            "ingested-at": ingested_at.isoformat(),
            "content-type": "application/json",
        }

        result = self.storage_client.upload_object(
            object_key=object_key,
            body=payload,
            content_type="application/json",
            metadata=metadata,
        )

        return StoredObject(
            bucket=result["bucket"],
            object_key=result["object_key"],
            etag=result["etag"],
            size_bytes=result["size_bytes"],
            content_type=result["content_type"],
            run_id=run_id,
            ingested_at=ingested_at,
        )

    @staticmethod
    def _validate_payloads(
        raw_payloads: dict,
        run_id: str,
    ) -> None:
        if not run_id or "/" in run_id or "\\" in run_id:
            raise BronzeStorageError("Invalid run ID")

        if not raw_payloads:
            raise BronzeStorageError("Raw payload batch cannot be empty")

        for payload in raw_payloads.values():
            if not isinstance(payload, bytes) or not payload:
                raise BronzeStorageError("Raw payload must be non-empty bytes")

    @staticmethod
    def _resolve_timestamp(value: datetime | None) -> datetime:
        timestamp = value if value is not None else datetime.now(UTC)

        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise BronzeStorageError(
                "Ingestion timestamp must be timezone-aware"
            )

        return timestamp.astimezone(UTC)
