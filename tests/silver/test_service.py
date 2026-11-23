from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import polars as pl
import pytest

from gridpulse.silver.models import SilverDatasetResult, SilverRunResult
from gridpulse.silver.service import SilverPipeline, SilverPipelineError


@pytest.fixture
def pipeline_components():
    weather_result = SilverDatasetResult(
        dataset_name="weather_daily",
        dataframe=pl.DataFrame({"location_id": ["bangkok"]}),
        natural_key=("location_id", "observation_date"),
    )

    ember_datasets = {
        "electricity_generation": SilverDatasetResult(
            dataset_name="electricity_generation",
            dataframe=pl.DataFrame({"entity_code": ["THA"]}),
            natural_key=("entity_code", "date", "series"),
        ),
        "power_sector_emissions": SilverDatasetResult(
            dataset_name="power_sector_emissions",
            dataframe=pl.DataFrame({"entity_code": ["THA"]}),
            natural_key=("entity_code", "date", "series"),
        ),
        "carbon_intensity": SilverDatasetResult(
            dataset_name="carbon_intensity",
            dataframe=pl.DataFrame({"entity_code": ["THA"]}),
            natural_key=("entity_code", "date"),
        ),
        "electricity_demand": SilverDatasetResult(
            dataset_name="electricity_demand",
            dataframe=pl.DataFrame({"entity_code": ["THA"]}),
            natural_key=("entity_code", "date"),
        ),
    }

    reader = Mock()
    reader.read_weather.return_value = {"bangkok": b"weather"}
    reader.read_ember.return_value = {"electricity-generation": b"ember"}

    transformer = Mock()
    transformer.transform_weather.return_value = weather_result
    transformer.transform_ember.return_value = SilverRunResult(
        run_id="run-123",
        datasets=ember_datasets,
    )

    writer = Mock()
    writer.write_dataset.side_effect = lambda result: [
        Path("data/silver") / result.dataset_name / "year=2025" / "data.parquet"
    ]

    project_config = SimpleNamespace(
        storage=SimpleNamespace(silver="data/silver")
    )
    locations_config = SimpleNamespace()
    sources_config = SimpleNamespace(
        sources=SimpleNamespace(
            ember=SimpleNamespace(datasets=["electricity-generation"])
        )
    )

    pipeline = SilverPipeline(
        project_config=project_config,
        locations_config=locations_config,
        sources_config=sources_config,
        reader=reader,
        transformer=transformer,
        writer=writer,
    )

    return pipeline, reader, transformer, writer


def test_run_processes_all_five_datasets(pipeline_components):
    pipeline, reader, transformer, writer = pipeline_components

    result = pipeline.run("run-123")

    assert result.run_id == "run-123"
    assert len(result.datasets) == 5
    assert result.total_rows == 5

    assert set(result.datasets) == {
        "weather_daily",
        "electricity_generation",
        "power_sector_emissions",
        "carbon_intensity",
        "electricity_demand",
    }

    reader.read_weather.assert_called_once_with("run-123")
    reader.read_ember.assert_called_once_with("run-123")

    transformer.transform_weather.assert_called_once_with(
        {"bangkok": b"weather"}
    )
    transformer.transform_ember.assert_called_once_with(
        {"electricity-generation": b"ember"},
        run_id="run-123",
    )

    assert writer.write_dataset.call_count == 5
    assert set(result.written_paths) == set(result.datasets)


def test_run_returns_written_paths(pipeline_components):
    pipeline, _, _, _ = pipeline_components

    result = pipeline.run("run-123")

    for paths in result.written_paths.values():
        assert len(paths) == 1
        assert paths[0].name == "data.parquet"


def test_run_rejects_empty_run_id(pipeline_components):
    pipeline, reader, _, writer = pipeline_components

    with pytest.raises(SilverPipelineError, match="run_id"):
        pipeline.run(" ")

    reader.read_weather.assert_not_called()
    writer.write_dataset.assert_not_called()


def test_run_wraps_reader_error(pipeline_components):
    pipeline, reader, _, _ = pipeline_components
    reader.read_weather.side_effect = RuntimeError("reader failure")

    with pytest.raises(SilverPipelineError, match="Silver pipeline failed"):
        pipeline.run("run-123")


def test_run_wraps_writer_error(pipeline_components):
    pipeline, _, _, writer = pipeline_components
    writer.write_dataset.side_effect = RuntimeError("writer failure")

    with pytest.raises(SilverPipelineError, match="Silver pipeline failed"):
        pipeline.run("run-123")
