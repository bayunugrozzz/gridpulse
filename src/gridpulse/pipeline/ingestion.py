from dataclasses import dataclass
from uuid import uuid4

from gridpulse.config import (
    get_settings,
    load_locations_config,
    load_project_config,
    load_sources_config,
)
from gridpulse.ingestion.ember.service import ingest_ember_with_payload
from gridpulse.ingestion.open_meteo.service import ingest_weather_with_payload
from gridpulse.storage.bronze import BronzeStorageService
from gridpulse.storage.models import StoredObject


@dataclass(frozen=True)
class IngestionRunResult:
    run_id: str
    weather_objects: tuple[StoredObject, ...]
    ember_objects: tuple[StoredObject, ...]

    @property
    def total_objects(self) -> int:
        return len(self.weather_objects) + len(self.ember_objects)


class IngestionPipelineError(Exception):
    pass


class IngestionPipeline:
    def __init__(
        self,
        storage: BronzeStorageService | None = None,
    ) -> None:
        self.storage = storage or BronzeStorageService()

    def run(self) -> IngestionRunResult:
        settings = get_settings()

        if settings.ember_api_key is None:
            raise IngestionPipelineError(
                "EMBER_API_KEY is required for ingestion"
            )

        project_config = load_project_config()
        locations_config = load_locations_config()
        sources_config = load_sources_config()

        run_id = uuid4().hex

        try:
            _, weather_payloads = ingest_weather_with_payload(
                project_config=project_config,
                locations_config=locations_config,
                source_config=sources_config.sources.open_meteo,
            )

            _, ember_payloads = ingest_ember_with_payload(
                project_config=project_config,
                locations_config=locations_config,
                source_config=sources_config.sources.ember,
                api_key=settings.ember_api_key.get_secret_value(),
            )

            weather_objects = self.storage.store_weather(
                raw_payloads=weather_payloads,
                run_id=run_id,
            )

            ember_objects = self.storage.store_ember(
                raw_payloads=ember_payloads,
                run_id=run_id,
            )

            return IngestionRunResult(
                run_id=run_id,
                weather_objects=tuple(weather_objects),
                ember_objects=tuple(ember_objects),
            )

        except Exception as exc:
            raise IngestionPipelineError(
                f"Ingestion pipeline failed for run '{run_id}'"
            ) from exc
