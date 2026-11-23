import typer

from gridpulse import __version__
from gridpulse.pipeline.ingestion import (
    IngestionPipeline,
    IngestionPipelineError,
)
from gridpulse.pipeline.orchestrator import (
    PipelineOrchestrator,
    PipelineOrchestratorError,
)
from gridpulse.quality.reporter import (
    QualityReporter,
    QualityReporterError,
)
from gridpulse.quality.validator import (
    QualityValidator,
    QualityValidatorError,
)

app = typer.Typer(
    name="gridpulse",
    help="Lightweight Energy and Climate Analytics Data Engineering Platform.",
    no_args_is_help=True,
)


@app.callback()
def main() -> None:
    pass


@app.command()
def version() -> None:
    typer.echo(f"GridPulse v{__version__}")


@app.command()
def ingest() -> None:
    try:
        result = IngestionPipeline().run()
    except IngestionPipelineError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc

    typer.echo("Ingestion completed successfully.")
    typer.echo(f"Run ID: {result.run_id}")
    typer.echo(f"Weather objects: {len(result.weather_objects)}")
    typer.echo(f"Ember objects: {len(result.ember_objects)}")
    typer.echo(f"Total Bronze objects: {result.total_objects}")


@app.command()
def run() -> None:
    try:
        result = PipelineOrchestrator().run()
    except PipelineOrchestratorError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc

    typer.echo("GridPulse pipeline completed successfully.")
    typer.echo(f"Run ID: {result.run_id}")
    typer.echo("")
    typer.echo("Ingestion")
    typer.echo(f"Bronze objects: {result.bronze_object_count}")
    typer.echo("")
    typer.echo("Silver")
    typer.echo(f"Datasets processed: {result.silver_dataset_count}")
    typer.echo(f"Total rows: {result.total_rows}")

    for dataset_name, dataset in result.silver_result.datasets.items():
        typer.echo(f"{dataset_name}: {dataset.row_count} rows")

    typer.echo("")
    typer.echo("Watermarks")

    for state_key, watermark in sorted(result.watermarks.items()):
        typer.echo(f"{state_key}: {watermark}")


@app.command()
def quality() -> None:
    try:
        report = QualityValidator().run()
        report_path = QualityReporter().write(report)
    except (QualityValidatorError, QualityReporterError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc

    typer.echo("Data quality validation completed.")
    typer.echo(f"Run ID: {report.run_id}")
    typer.echo(f"Overall status: {report.status}")

    for dataset in report.dataset_results:
        typer.echo(
            f"{dataset.dataset_name}: "
            f"{dataset.status} "
            f"({dataset.row_count} rows)"
        )

    typer.echo("")
    typer.echo(f"Total checks: {len(report.checks)}")

    for status in ("PASS", "WARN", "FAIL", "ERROR"):
        count = sum(
            check.status == status
            for check in report.checks
        )
        typer.echo(f"{status}: {count}")

    typer.echo(f"Report: {report_path}")

    if report.status in ("FAIL", "ERROR"):
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
