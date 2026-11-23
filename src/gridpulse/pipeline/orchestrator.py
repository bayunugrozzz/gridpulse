from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import uuid4

from gridpulse.config import (
    load_locations_config,
    load_project_config,
    load_sources_config,
)
from gridpulse.ingestion.ember.models import EmberDataset
from gridpulse.metadata.repository import MetadataRepository
from gridpulse.pipeline.date_range import DateRange, DateRangeCalculator
from gridpulse.pipeline.ingestion import (
    IngestionPipeline,
    IngestionRunResult,
)
from gridpulse.silver.models import SilverRunResult
from gridpulse.silver.service import SilverPipeline

STATE_KEYS = {
    "weather_daily": "open_meteo:weather_daily",
    "electricity-generation": "ember:electricity-generation",
    "power-sector-emissions": "ember:power-sector-emissions",
    "carbon-intensity": "ember:carbon-intensity",
    "electricity-demand": "ember:electricity-demand",
}

DATE_COLUMNS = {
    "weather_daily": "observation_date",
    "electricity_generation": "date",
    "power_sector_emissions": "date",
    "carbon_intensity": "date",
    "electricity_demand": "date",
}

SILVER_STATE_KEYS = {
    "weather_daily": "open_meteo:weather_daily",
    "electricity_generation": "ember:electricity-generation",
    "power_sector_emissions": "ember:power-sector-emissions",
    "carbon_intensity": "ember:carbon-intensity",
    "electricity_demand": "ember:electricity-demand",
}


@dataclass(frozen=True)
class PipelineExecutionResult:
    run_id: str
    ingestion_result: IngestionRunResult
    silver_result: SilverRunResult
    watermarks: dict[str, date]

    @property
    def bronze_object_count(self) -> int:
        return self.ingestion_result.total_objects

    @property
    def silver_dataset_count(self) -> int:
        return len(self.silver_result.datasets)

    @property
    def total_rows(self) -> int:
        return self.silver_result.total_rows


class PipelineOrchestratorError(Exception):
    pass


class PipelineOrchestrator:
    def __init__(
        self,
        metadata_repository: MetadataRepository | None = None,
        ingestion_pipeline: IngestionPipeline | None = None,
        silver_pipeline: SilverPipeline | None = None,
    ) -> None:
        self.metadata_repository = (
            metadata_repository
            if metadata_repository is not None
            else MetadataRepository()
        )
        self.ingestion_pipeline = (
            ingestion_pipeline
            if ingestion_pipeline is not None
            else IngestionPipeline()
        )
        self.silver_pipeline = silver_pipeline

    def run(self) -> PipelineExecutionResult:
        run_id = uuid4().hex
        started_at = datetime.now(UTC)

        self.metadata_repository.start_run(
            run_id=run_id,
            started_at=started_at,
        )

        try:
            project_config = load_project_config()
            locations_config = load_locations_config()
            sources_config = load_sources_config()

            date_calculator = DateRangeCalculator(
                analysis=project_config.analysis,
                incremental=sources_config.incremental,
            )

            weather_state = self.metadata_repository.get_state(
                STATE_KEYS["weather_daily"]
            )

            weather_date_range = date_calculator.open_meteo(
                watermark=(
                    weather_state.watermark_date
                    if weather_state is not None
                    else None
                )
            )

            ember_date_ranges: dict[EmberDataset, DateRange] = {}

            for dataset in sources_config.sources.ember.datasets:
                state_key = STATE_KEYS[dataset]
                state = self.metadata_repository.get_state(state_key)

                ember_date_ranges[dataset] = date_calculator.ember(
                    watermark=(
                        state.watermark_date
                        if state is not None
                        else None
                    )
                )

            ingestion_result = self.ingestion_pipeline.run(
                run_id=run_id,
                weather_date_range=weather_date_range,
                ember_date_ranges=ember_date_ranges,
            )

            if ingestion_result.run_id != run_id:
                raise PipelineOrchestratorError(
                    "Ingestion returned an unexpected run ID"
                )

            silver_pipeline = self.silver_pipeline or SilverPipeline(
                project_config=project_config,
                locations_config=locations_config,
                sources_config=sources_config,
            )

            silver_result = silver_pipeline.run(run_id=run_id)

            if silver_result.run_id != run_id:
                raise PipelineOrchestratorError(
                    "Silver returned an unexpected run ID"
                )

            watermarks = self._extract_watermarks(silver_result)

            completed_at = datetime.now(UTC)

            self.metadata_repository.complete_success(
                run_id=run_id,
                completed_at=completed_at,
                bronze_object_count=ingestion_result.total_objects,
                silver_dataset_count=len(silver_result.datasets),
                watermarks=watermarks,
            )

            return PipelineExecutionResult(
                run_id=run_id,
                ingestion_result=ingestion_result,
                silver_result=silver_result,
                watermarks=watermarks,
            )

        except Exception as exc:
            try:
                self.metadata_repository.mark_failed(
                    run_id=run_id,
                    completed_at=datetime.now(UTC),
                    error_message=f"{type(exc).__name__}: {exc}",
                )
            except Exception:
                pass

            if isinstance(exc, PipelineOrchestratorError):
                raise

            raise PipelineOrchestratorError(
                f"Pipeline execution failed for run '{run_id}'"
            ) from exc

    @staticmethod
    def _extract_watermarks(
        silver_result: SilverRunResult,
    ) -> dict[str, date]:
        expected_datasets = set(DATE_COLUMNS)
        actual_datasets = set(silver_result.datasets)

        if actual_datasets != expected_datasets:
            missing = sorted(expected_datasets - actual_datasets)
            unexpected = sorted(actual_datasets - expected_datasets)

            raise PipelineOrchestratorError(
                "Silver dataset mismatch. "
                f"Missing: {missing}; unexpected: {unexpected}"
            )

        watermarks: dict[str, date] = {}

        for dataset_name, date_column in DATE_COLUMNS.items():
            dataset_result = silver_result.datasets[dataset_name]
            dataframe = dataset_result.dataframe

            if dataframe.is_empty():
                raise PipelineOrchestratorError(
                    f"Silver dataset '{dataset_name}' is empty"
                )

            if date_column not in dataframe.columns:
                raise PipelineOrchestratorError(
                    f"Date column '{date_column}' is missing "
                    f"from dataset '{dataset_name}'"
                )

            watermark_date = dataframe.get_column(date_column).max()

            if not isinstance(watermark_date, date) or isinstance(
                watermark_date,
                datetime,
            ):
                raise PipelineOrchestratorError(
                    f"Invalid watermark date in dataset '{dataset_name}'"
                )

            state_key = SILVER_STATE_KEYS[dataset_name]
            watermarks[state_key] = watermark_date

        return watermarks
