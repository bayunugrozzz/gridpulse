from dataclasses import dataclass
from uuid import uuid4

from gridpulse.config import (
    get_settings,
    load_locations_config,
    load_project_config,
    load_sources_config,
)
from gridpulse.ingestion.ember.models import EmberDataset
from gridpulse.ingestion.ember.service import ingest_ember_with_payload
from gridpulse.ingestion.open_meteo.service import ingest_weather_with_payload
from gridpulse.pipeline.date_range import DateRange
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

    def run(
        self,
        run_id: str | None = None,
        weather_date_range: DateRange | None = None,
        ember_date_ranges: dict[EmberDataset, DateRange] | None = None,
    ) -> IngestionRunResult:
        settings = get_settings()

        if settings.ember_api_key is None:
            raise IngestionPipelineError(
                "EMBER_API_KEY is required for ingestion"
            )

        project_config = load_project_config()
        locations_config = load_locations_config()
        sources_config = load_sources_config()

        run_id = run_id or uuid4().hex

        if not run_id.strip():
            raise IngestionPipelineError("run_id must not be empty")

        try:
            weather_kwargs = {
                "project_config": project_config,
                "locations_config": locations_config,
                "source_config": sources_config.sources.open_meteo,
            }

            if weather_date_range is not None:
                weather_kwargs["date_range"] = weather_date_range

            _, weather_payloads = ingest_weather_with_payload(
                **weather_kwargs
            )

            ember_kwargs = {
                "project_config": project_config,
                "locations_config": locations_config,
                "source_config": sources_config.sources.ember,
                "api_key": settings.ember_api_key.get_secret_value(),
            }

            if ember_date_ranges is not None:
                ember_kwargs["date_ranges"] = ember_date_ranges

            _, ember_payloads = ingest_ember_with_payload(
                **ember_kwargs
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
