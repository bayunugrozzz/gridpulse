from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from pydantic import SecretStr

from gridpulse.pipeline import ingestion
from gridpulse.pipeline.ingestion import (
    IngestionPipeline,
    IngestionPipelineError,
)


@pytest.fixture
def pipeline_dependencies(monkeypatch):
    project_config = object()
    locations_config = object()
    sources_config = SimpleNamespace(
        sources=SimpleNamespace(
            open_meteo=object(),
            ember=object(),
        )
    )

    settings = SimpleNamespace(
        ember_api_key=SecretStr("test-api-key")
    )

    storage = MagicMock()
    storage.store_weather.return_value = ["weather-object"]
    storage.store_ember.return_value = ["ember-object"]

    monkeypatch.setattr(
        ingestion,
        "get_settings",
        lambda: settings,
    )
    monkeypatch.setattr(
        ingestion,
        "load_project_config",
        lambda: project_config,
    )
    monkeypatch.setattr(
        ingestion,
        "load_locations_config",
        lambda: locations_config,
    )
    monkeypatch.setattr(
        ingestion,
        "load_sources_config",
        lambda: sources_config,
    )

    weather_payloads = [b'{"source": "weather"}']
    ember_payloads = {"generation": b'{"source": "ember"}'}

    weather_ingestion = MagicMock(
        return_value=(None, weather_payloads)
    )
    ember_ingestion = MagicMock(
        return_value=(None, ember_payloads)
    )

    monkeypatch.setattr(
        ingestion,
        "ingest_weather_with_payload",
        weather_ingestion,
    )
    monkeypatch.setattr(
        ingestion,
        "ingest_ember_with_payload",
        ember_ingestion,
    )

    return SimpleNamespace(
        settings=settings,
        project_config=project_config,
        locations_config=locations_config,
        sources_config=sources_config,
        storage=storage,
        weather_payloads=weather_payloads,
        ember_payloads=ember_payloads,
        weather_ingestion=weather_ingestion,
        ember_ingestion=ember_ingestion,
    )


def test_pipeline_runs_successfully(pipeline_dependencies):
    dependencies = pipeline_dependencies

    result = IngestionPipeline(
        storage=dependencies.storage
    ).run()

    assert result.run_id
    assert result.weather_objects == ("weather-object",)
    assert result.ember_objects == ("ember-object",)
    assert result.total_objects == 2

    dependencies.weather_ingestion.assert_called_once_with(
        project_config=dependencies.project_config,
        locations_config=dependencies.locations_config,
        source_config=dependencies.sources_config.sources.open_meteo,
    )

    dependencies.ember_ingestion.assert_called_once_with(
        project_config=dependencies.project_config,
        locations_config=dependencies.locations_config,
        source_config=dependencies.sources_config.sources.ember,
        api_key="test-api-key",
    )

    dependencies.storage.store_weather.assert_called_once_with(
        raw_payloads=dependencies.weather_payloads,
        run_id=result.run_id,
    )

    dependencies.storage.store_ember.assert_called_once_with(
        raw_payloads=dependencies.ember_payloads,
        run_id=result.run_id,
    )


def test_pipeline_requires_ember_api_key(
    pipeline_dependencies,
    monkeypatch,
):
    dependencies = pipeline_dependencies
    dependencies.settings.ember_api_key = None

    pipeline = IngestionPipeline(
        storage=dependencies.storage
    )

    with pytest.raises(
        IngestionPipelineError,
        match="EMBER_API_KEY is required",
    ):
        pipeline.run()

    dependencies.weather_ingestion.assert_not_called()
    dependencies.ember_ingestion.assert_not_called()


def test_pipeline_wraps_ingestion_error(
    pipeline_dependencies,
):
    dependencies = pipeline_dependencies
    dependencies.weather_ingestion.side_effect = RuntimeError(
        "Source unavailable"
    )

    pipeline = IngestionPipeline(
        storage=dependencies.storage
    )

    with pytest.raises(
        IngestionPipelineError,
        match="Ingestion pipeline failed",
    ) as exc_info:
        pipeline.run()

    assert isinstance(exc_info.value.__cause__, RuntimeError)
    dependencies.storage.store_weather.assert_not_called()
    dependencies.storage.store_ember.assert_not_called()
