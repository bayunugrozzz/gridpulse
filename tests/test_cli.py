from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner

from gridpulse import __version__
from gridpulse.cli import app
from gridpulse.pipeline.ingestion import IngestionPipelineError
from gridpulse.pipeline.orchestrator import PipelineOrchestratorError
from gridpulse.quality.reporter import QualityReporterError
from gridpulse.quality.validator import QualityValidatorError

runner = CliRunner()


def test_version_displays_application_version():
    result = runner.invoke(app, ["version"])

    assert result.exit_code == 0
    assert f"GridPulse v{__version__}" in result.output


def test_ingest_displays_success_summary(monkeypatch):
    pipeline = MagicMock()
    pipeline.run.return_value = SimpleNamespace(
        run_id="test-run-123",
        weather_objects=(object(), object()),
        ember_objects=(object(), object(), object()),
        total_objects=5,
    )

    monkeypatch.setattr(
        "gridpulse.cli.IngestionPipeline",
        lambda: pipeline,
    )

    result = runner.invoke(app, ["ingest"])

    assert result.exit_code == 0
    assert "Ingestion completed successfully." in result.output
    assert "Run ID: test-run-123" in result.output
    assert "Weather objects: 2" in result.output
    assert "Ember objects: 3" in result.output
    assert "Total Bronze objects: 5" in result.output
    pipeline.run.assert_called_once_with()


def test_ingest_handles_pipeline_error(monkeypatch):
    pipeline = MagicMock()
    pipeline.run.side_effect = IngestionPipelineError(
        "EMBER_API_KEY is required for ingestion"
    )

    monkeypatch.setattr(
        "gridpulse.cli.IngestionPipeline",
        lambda: pipeline,
    )

    result = runner.invoke(app, ["ingest"])

    assert result.exit_code == 1
    assert "EMBER_API_KEY is required for ingestion" in result.output


def test_run_displays_success_summary(monkeypatch):
    pipeline = MagicMock()
    pipeline.run.return_value = SimpleNamespace(
        run_id="test-run-456",
        bronze_object_count=8,
        silver_dataset_count=5,
        total_rows=7048,
        silver_result=SimpleNamespace(
            datasets={
                "weather_daily": SimpleNamespace(row_count=4384),
                "electricity_generation": SimpleNamespace(row_count=1188),
                "power_sector_emissions": SimpleNamespace(row_count=1188),
                "carbon_intensity": SimpleNamespace(row_count=144),
                "electricity_demand": SimpleNamespace(row_count=144),
            }
        ),
        watermarks={
            "open_meteo:weather_daily": date(2025, 12, 31),
            "ember:electricity-generation": date(2025, 12, 1),
        },
    )

    monkeypatch.setattr(
        "gridpulse.cli.PipelineOrchestrator",
        lambda: pipeline,
    )

    result = runner.invoke(app, ["run"])

    assert result.exit_code == 0
    assert "GridPulse pipeline completed successfully." in result.output
    assert "Run ID: test-run-456" in result.output
    assert "Bronze objects: 8" in result.output
    assert "Datasets processed: 5" in result.output
    assert "Total rows: 7048" in result.output
    assert "weather_daily: 4384 rows" in result.output
    assert "electricity_generation: 1188 rows" in result.output
    assert "open_meteo:weather_daily: 2025-12-31" in result.output
    pipeline.run.assert_called_once_with()


def test_run_handles_orchestrator_error(monkeypatch):
    pipeline = MagicMock()
    pipeline.run.side_effect = PipelineOrchestratorError(
        "Pipeline execution failed"
    )

    monkeypatch.setattr(
        "gridpulse.cli.PipelineOrchestrator",
        lambda: pipeline,
    )

    result = runner.invoke(app, ["run"])

    assert result.exit_code == 1
    assert "Pipeline execution failed" in result.output


def test_quality_displays_success_summary(monkeypatch):
    report = SimpleNamespace(
        run_id="quality-run-123",
        status="PASS",
        dataset_results=[
            SimpleNamespace(
                dataset_name="weather_daily",
                status="PASS",
                row_count=4384,
            ),
            SimpleNamespace(
                dataset_name="electricity_generation",
                status="PASS",
                row_count=1188,
            ),
        ],
        checks=[
            SimpleNamespace(status="PASS"),
            SimpleNamespace(status="PASS"),
            SimpleNamespace(status="WARN"),
        ],
    )

    validator = MagicMock()
    validator.run.return_value = report

    reporter = MagicMock()
    reporter.write.return_value = "reports/quality/test-report.json"

    monkeypatch.setattr(
        "gridpulse.cli.QualityValidator",
        lambda: validator,
    )
    monkeypatch.setattr(
        "gridpulse.cli.QualityReporter",
        lambda: reporter,
    )

    result = runner.invoke(app, ["quality"])

    assert result.exit_code == 0
    assert "Data quality validation completed." in result.output
    assert "Run ID: quality-run-123" in result.output
    assert "Overall status: PASS" in result.output
    assert "weather_daily: PASS (4384 rows)" in result.output
    assert "Total checks: 3" in result.output
    assert "PASS: 2" in result.output
    assert "WARN: 1" in result.output
    assert "FAIL: 0" in result.output
    assert "ERROR: 0" in result.output
    assert "test-report.json" in result.output

    validator.run.assert_called_once_with()
    reporter.write.assert_called_once_with(report)


@pytest.mark.parametrize("status", ["FAIL", "ERROR"])
def test_quality_exits_with_error_for_failed_report(
    monkeypatch,
    status,
):
    report = SimpleNamespace(
        run_id="quality-run-failed",
        status=status,
        dataset_results=[],
        checks=[SimpleNamespace(status=status)],
    )

    validator = MagicMock()
    validator.run.return_value = report

    reporter = MagicMock()
    reporter.write.return_value = "reports/quality/failed-report.json"

    monkeypatch.setattr(
        "gridpulse.cli.QualityValidator",
        lambda: validator,
    )
    monkeypatch.setattr(
        "gridpulse.cli.QualityReporter",
        lambda: reporter,
    )

    result = runner.invoke(app, ["quality"])

    assert result.exit_code == 1
    assert f"Overall status: {status}" in result.output
    assert f"{status}: 1" in result.output
    reporter.write.assert_called_once_with(report)


@pytest.mark.parametrize(
    ("component", "exception", "message"),
    [
        (
            "validator",
            QualityValidatorError("Quality validation failed"),
            "Quality validation failed",
        ),
        (
            "reporter",
            QualityReporterError("Unable to write quality report"),
            "Unable to write quality report",
        ),
    ],
)
def test_quality_handles_component_errors(
    monkeypatch,
    component,
    exception,
    message,
):
    validator = MagicMock()
    reporter = MagicMock()

    if component == "validator":
        validator.run.side_effect = exception
    else:
        validator.run.return_value = SimpleNamespace(
            run_id="quality-run-123",
            status="PASS",
            dataset_results=[],
            checks=[],
        )
        reporter.write.side_effect = exception

    monkeypatch.setattr(
        "gridpulse.cli.QualityValidator",
        lambda: validator,
    )
    monkeypatch.setattr(
        "gridpulse.cli.QualityReporter",
        lambda: reporter,
    )

    result = runner.invoke(app, ["quality"])

    assert result.exit_code == 1
    assert message in result.output
