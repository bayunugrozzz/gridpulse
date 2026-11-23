from pathlib import Path

from gridpulse.config.models import (
    LocationsConfig,
    ProjectConfig,
    SourcesConfig,
)
from gridpulse.silver.models import SilverRunResult
from gridpulse.silver.reader import SilverReader
from gridpulse.silver.transformer import SilverTransformer
from gridpulse.silver.writer import SilverWriter


class SilverPipelineError(Exception):
    pass


class SilverPipeline:
    def __init__(
        self,
        project_config: ProjectConfig,
        locations_config: LocationsConfig,
        sources_config: SourcesConfig,
        reader: SilverReader | None = None,
        transformer: SilverTransformer | None = None,
        writer: SilverWriter | None = None,
    ) -> None:
        self.project_config = project_config
        self.locations_config = locations_config
        self.sources_config = sources_config

        self.reader = (
            reader
            if reader is not None
            else SilverReader(
                locations_config=locations_config,
                ember_datasets=sources_config.sources.ember.datasets,
            )
        )

        self.transformer = (
            transformer
            if transformer is not None
            else SilverTransformer(
                locations_config=locations_config,
            )
        )

        self.writer = (
            writer
            if writer is not None
            else SilverWriter(
                storage_path=project_config.storage.silver,
            )
        )

    def run(self, run_id: str) -> SilverRunResult:
        if not run_id.strip():
            raise SilverPipelineError("run_id must not be empty")

        try:
            weather_payloads = self.reader.read_weather(run_id)
            ember_payloads = self.reader.read_ember(run_id)

            weather_result = self.transformer.transform_weather(
                weather_payloads
            )
            ember_result = self.transformer.transform_ember(
                ember_payloads,
                run_id=run_id,
            )

            datasets = {
                weather_result.dataset_name: weather_result,
                **ember_result.datasets,
            }

            written_paths: dict[str, list[Path]] = {}

            for dataset_name, dataset_result in datasets.items():
                written_paths[dataset_name] = (
                    self.writer.write_dataset(dataset_result)
                )

            return SilverRunResult(
                run_id=run_id,
                datasets=datasets,
                written_paths=written_paths,
            )

        except Exception as exc:
            if isinstance(exc, SilverPipelineError):
                raise

            raise SilverPipelineError(
                f"Silver pipeline failed for run '{run_id}'"
            ) from exc
