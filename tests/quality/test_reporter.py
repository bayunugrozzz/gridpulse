import json
from datetime import UTC, datetime

import pytest

from gridpulse.quality.models import (
    DatasetQualityResult,
    QualityCheckResult,
    QualityReport,
)
from gridpulse.quality.reporter import (
    QualityReporter,
    QualityReporterError,
)


@pytest.fixture
def quality_report():
    schema_check = QualityCheckResult(
        check_name="schema",
        dataset_name="weather_daily",
        status="PASS",
        severity="error",
        rows_checked=100,
        failed_rows=0,
        message="Schema validation passed",
    )

    validity_check = QualityCheckResult(
        check_name="validity",
        dataset_name="weather_daily",
        status="WARN",
        severity="warning",
        rows_checked=100,
        failed_rows=2,
        message="Values outside configured ranges were found",
        details={"invalid_count": 2},
    )

    consistency_check = QualityCheckResult(
        check_name="generation_emissions_consistency",
        dataset_name=None,
        status="PASS",
        severity="error",
        rows_checked=50,
        failed_rows=0,
        message="Datasets are consistent",
    )

    dataset = DatasetQualityResult(
        dataset_name="weather_daily",
        status="WARN",
        row_count=100,
        checks=(schema_check, validity_check),
    )

    return QualityReport(
        run_id="test-run-123",
        executed_at=datetime(2026, 11, 23, 2, 19, 14, tzinfo=UTC),
        status="WARN",
        dataset_results=(dataset,),
        checks=(
            schema_check,
            validity_check,
            consistency_check,
        ),
    )


def test_reporter_writes_json_file(tmp_path, quality_report):
    reporter = QualityReporter(output_dir=tmp_path)

    output_path = reporter.write(quality_report)

    assert output_path.exists()
    assert output_path.name == "quality_report_test-run-123.json"


def test_reporter_builds_expected_summary(tmp_path, quality_report):
    reporter = QualityReporter(output_dir=tmp_path)

    output_path = reporter.write(quality_report)
    payload = json.loads(output_path.read_text(encoding="utf-8"))

    assert payload["report_version"] == "1.0"
    assert payload["run_id"] == "test-run-123"
    assert payload["status"] == "WARN"

    assert payload["summary"] == {
        "total_datasets": 1,
        "total_rows": 100,
        "total_checks": 3,
        "status_counts": {
            "PASS": 2,
            "WARN": 1,
            "FAIL": 0,
            "ERROR": 0,
        },
    }


def test_reporter_serializes_datetime_as_iso8601(
    tmp_path,
    quality_report,
):
    reporter = QualityReporter(output_dir=tmp_path)

    output_path = reporter.write(quality_report)
    payload = json.loads(output_path.read_text(encoding="utf-8"))

    assert payload["executed_at"] == "2026-11-23T02:19:14+00:00"


def test_reporter_includes_dataset_and_check_details(
    tmp_path,
    quality_report,
):
    reporter = QualityReporter(output_dir=tmp_path)

    output_path = reporter.write(quality_report)
    payload = json.loads(output_path.read_text(encoding="utf-8"))

    dataset = payload["datasets"][0]

    assert dataset["dataset_name"] == "weather_daily"
    assert dataset["row_count"] == 100
    assert len(dataset["checks"]) == 2

    validity = payload["checks"][1]

    assert validity["check_name"] == "validity"
    assert validity["details"] == {"invalid_count": 2}

    consistency = payload["checks"][2]

    assert consistency["dataset_name"] is None
    assert consistency["status"] == "PASS"


def test_reporter_overwrites_existing_run_report(
    tmp_path,
    quality_report,
):
    reporter = QualityReporter(output_dir=tmp_path)

    first_path = reporter.write(quality_report)
    first_content = first_path.read_text(encoding="utf-8")

    second_path = reporter.write(quality_report)

    assert first_path == second_path
    assert second_path.exists()
    assert second_path.read_text(encoding="utf-8") == first_content


def test_reporter_rejects_unsafe_run_id(tmp_path, quality_report):
    unsafe_report = QualityReport(
        run_id="../invalid-run",
        executed_at=quality_report.executed_at,
        status=quality_report.status,
        dataset_results=quality_report.dataset_results,
        checks=quality_report.checks,
    )

    reporter = QualityReporter(output_dir=tmp_path)

    with pytest.raises(QualityReporterError):
        reporter.write(unsafe_report)

    assert list(tmp_path.iterdir()) == []
