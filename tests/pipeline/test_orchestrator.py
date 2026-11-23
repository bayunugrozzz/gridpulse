from datetime import UTC, date, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import polars as pl
import pytest

from gridpulse.config.models import AnalysisConfig, IncrementalConfig
from gridpulse.ingestion.ember.models import EmberDataset
from gridpulse.metadata.models import PipelineState
from gridpulse.pipeline import orchestrator
from gridpulse.pipeline.date_range import DateRange
from gridpulse.pipeline.ingestion import IngestionRunResult
from gridpulse.pipeline.orchestrator import (
    PipelineOrchestrator,
    PipelineOrchestratorError,
)
from gridpulse.silver.models import (
    SilverDatasetResult,
    SilverRunResult,
)

DATASET_DATES = {
    "weather_daily": ("observation_date", date(2025, 12, 31)),
    "electricity_generation": ("date", date(2025, 12, 1)),
    "power_sector_emissions": ("date", date(2025, 12, 1)),
    "carbon_intensity": ("date", date(2025, 12, 1)),
    "electricity_demand": ("date", date(2025, 12, 1)),
}

EMBER_DATASETS: tuple[EmberDataset, ...] = (
    "electricity-generation",
    "power-sector-emissions",
    "carbon-intensity",
    "electricity-demand",
)


@pytest.fixture
def orchestrator_dependencies(monkeypatch):
    project_config = SimpleNamespace(
        analysis=AnalysisConfig(
            start_date=date(2023, 1, 1),
            end_date=date(2025, 12, 31),
        )
    )

    sources_config = SimpleNamespace(
        incremental=IncrementalConfig(
            enabled=True,
            open_meteo_lookback_days=7,
            ember_lookback_months=3,
        ),
        sources=SimpleNamespace(
            ember=SimpleNamespace(
                datasets=EMBER_DATASETS,
            )
        ),
    )

    locations_config = object()

    metadata_repository = MagicMock()

    metadata_repository.get_state.side_effect = lambda state_key: {
        "open_meteo:weather_daily": PipelineState(
            state_key="open_meteo:weather_daily",
            watermark_date=date(2025, 12, 31),
            last_successful_run_id="previous-run",
            updated_at=datetime(2026, 1, 1, tzinfo=UTC),
        ),
        "ember:electricity-generation": PipelineState(
            state_key="ember:electricity-generation",
            watermark_date=date(2025, 12, 1),
            last_successful_run_id="previous-run",
            updated_at=datetime(2026, 1, 1, tzinfo=UTC),
        ),
    }.get(state_key)

    ingestion_pipeline = MagicMock()
    silver_pipeline = MagicMock()

    def create_silver_result(
        run_id: str,
        datasets: set[str] | None = None,
    ) -> SilverRunResult:
        selected_datasets = datasets or set(DATASET_DATES)
        results = {}

        for dataset_name, (column, max_date) in DATASET_DATES.items():
            if dataset_name not in selected_datasets:
                continue

            results[dataset_name] = SilverDatasetResult(
                dataset_name=dataset_name,
                dataframe=pl.DataFrame(
                    {column: [max_date]},
                    schema={column: pl.Date},
                ),
                natural_key=("id",),
            )

        return SilverRunResult(
            run_id=run_id,
            datasets=results,
        )

    ingestion_pipeline.run.return_value = IngestionRunResult(
        run_id="test-run",
        weather_objects=(),
        ember_objects=(),
    )

    silver_pipeline.run.side_effect = lambda run_id: create_silver_result(
        run_id
    )

    monkeypatch.setattr(
        orchestrator,
        "load_project_config",
        lambda: project_config,
    )
    monkeypatch.setattr(
        orchestrator,
        "load_locations_config",
        lambda: locations_config,
    )
    monkeypatch.setattr(
        orchestrator,
        "load_sources_config",
        lambda: sources_config,
    )

    return SimpleNamespace(
        project_config=project_config,
        sources_config=sources_config,
        metadata_repository=metadata_repository,
        ingestion_pipeline=ingestion_pipeline,
        silver_pipeline=silver_pipeline,
        create_silver_result=create_silver_result,
    )


def test_orchestrator_runs_successfully(orchestrator_dependencies):
    dependencies = orchestrator_dependencies
    dependencies.ingestion_pipeline.run.side_effect = lambda run_id, **kwargs: (
        IngestionRunResult(
            run_id=run_id,
            weather_objects=(),
            ember_objects=(),
        )
    )

    result = PipelineOrchestrator(
        metadata_repository=dependencies.metadata_repository,
        ingestion_pipeline=dependencies.ingestion_pipeline,
        silver_pipeline=dependencies.silver_pipeline,
    ).run()

    assert result.run_id
    assert result.silver_dataset_count == 5
    assert result.watermarks == {
        "open_meteo:weather_daily": date(2025, 12, 31),
        "ember:electricity-generation": date(2025, 12, 1),
        "ember:power-sector-emissions": date(2025, 12, 1),
        "ember:carbon-intensity": date(2025, 12, 1),
        "ember:electricity-demand": date(2025, 12, 1),
    }

    dependencies.metadata_repository.start_run.assert_called_once()
    dependencies.metadata_repository.complete_success.assert_called_once()
    dependencies.metadata_repository.mark_failed.assert_not_called()

    call_kwargs = dependencies.ingestion_pipeline.run.call_args.kwargs

    assert call_kwargs["weather_date_range"] == DateRange(
        start_date=date(2025, 12, 24),
        end_date=date(2025, 12, 31),
    )

    assert call_kwargs["ember_date_ranges"][
        "electricity-generation"
    ] == DateRange(
        start_date=date(2025, 9, 1),
        end_date=date(2025, 12, 31),
    )

    assert call_kwargs["ember_date_ranges"][
        "power-sector-emissions"
    ] == DateRange(
        start_date=date(2023, 1, 1),
        end_date=date(2025, 12, 31),
    )

    dependencies.silver_pipeline.run.assert_called_once_with(
        run_id=result.run_id
    )


def test_orchestrator_marks_run_failed_when_ingestion_fails(
    orchestrator_dependencies,
):
    dependencies = orchestrator_dependencies
    dependencies.ingestion_pipeline.run.side_effect = RuntimeError(
        "Source unavailable"
    )

    pipeline = PipelineOrchestrator(
        metadata_repository=dependencies.metadata_repository,
        ingestion_pipeline=dependencies.ingestion_pipeline,
        silver_pipeline=dependencies.silver_pipeline,
    )

    with pytest.raises(
        PipelineOrchestratorError,
        match="Pipeline execution failed",
    ):
        pipeline.run()

    dependencies.metadata_repository.mark_failed.assert_called_once()
    dependencies.metadata_repository.complete_success.assert_not_called()
    dependencies.silver_pipeline.run.assert_not_called()


def test_orchestrator_rejects_incomplete_silver_result(
    orchestrator_dependencies,
):
    dependencies = orchestrator_dependencies
    dependencies.ingestion_pipeline.run.side_effect = lambda run_id, **kwargs: (
        IngestionRunResult(
            run_id=run_id,
            weather_objects=(),
            ember_objects=(),
        )
    )

    dependencies.silver_pipeline.run.side_effect = lambda run_id: (
        dependencies.create_silver_result(
            run_id,
            datasets={
                "weather_daily",
                "electricity_generation",
                "power_sector_emissions",
                "carbon_intensity",
            },
        )
    )

    pipeline = PipelineOrchestrator(
        metadata_repository=dependencies.metadata_repository,
        ingestion_pipeline=dependencies.ingestion_pipeline,
        silver_pipeline=dependencies.silver_pipeline,
    )

    with pytest.raises(
        PipelineOrchestratorError,
        match="Silver dataset mismatch",
    ):
        pipeline.run()

    dependencies.metadata_repository.mark_failed.assert_called_once()
    dependencies.metadata_repository.complete_success.assert_not_called()
