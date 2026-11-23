from gridpulse.config.models import LocationsConfig
from gridpulse.ingestion.ember.models import EmberDataset
from gridpulse.storage.minio_client import (
    MinIOClient,
    MinIOStorageError,
)


class SilverReaderError(Exception):
    pass


class SilverReader:
    def __init__(
        self,
        locations_config: LocationsConfig,
        ember_datasets: list[EmberDataset],
        storage_client: MinIOClient | None = None,
    ) -> None:
        self.locations_config = locations_config
        self.ember_datasets = ember_datasets
        self.storage_client = (
            storage_client if storage_client is not None else MinIOClient()
        )

    def read_weather(self, run_id: str) -> dict[str, bytes]:
        payloads = {}

        for location in self.locations_config.locations:
            prefix = (
                "open_meteo/daily/"
                f"location_id={location.location_id}/"
            )
            payloads[location.location_id] = self._read_payload(
                prefix=prefix,
                run_id=run_id,
            )

        return payloads

    def read_ember(self, run_id: str) -> dict[EmberDataset, bytes]:
        payloads = {}

        for dataset in self.ember_datasets:
            prefix = f"ember/{dataset}/"
            payloads[dataset] = self._read_payload(
                prefix=prefix,
                run_id=run_id,
            )

        return payloads

    def _read_payload(self, prefix: str, run_id: str) -> bytes:
        try:
            object_keys = self.storage_client.list_objects(prefix)
            matching_keys = []

            for object_key in object_keys:
                metadata = self.storage_client.get_object_metadata(
                    object_key
                )
                if metadata.get("run-id") == run_id:
                    matching_keys.append(object_key)

            if len(matching_keys) != 1:
                raise SilverReaderError(
                    "Expected exactly one Bronze object for "
                    f"prefix '{prefix}' and run '{run_id}'"
                )

            payload = self.storage_client.download_object(matching_keys[0])

            if not payload:
                raise SilverReaderError(
                    f"Bronze object is empty for prefix '{prefix}'"
                )

            return payload

        except MinIOStorageError as exc:
            raise SilverReaderError(
                f"Unable to read Bronze data for prefix '{prefix}'"
            ) from exc
