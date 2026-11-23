from datetime import UTC, datetime

from gridpulse.quality.models import (
    DatasetQualityResult,
    QualityCheckResult,
    QualityReport,
)


def test_quality_check_result():
    result = QualityCheckResult(
        check_name="schema",
        dataset_name="weather_daily",
        status="PASS",
        severity="error",
        rows_checked=100,
        failed_rows=0,
        message="Schema is valid",
    )

    assert result.check_name == "schema"
    assert result.dataset_name == "weather_daily"
    assert result.status == "PASS"
    assert result.rows_checked == 100
    assert result.failed_rows == 0
    assert result.details == {}


def test_dataset_quality_result():
    check = QualityCheckResult(
        check_name="completeness",
        dataset_name="weather_daily",
        status="WARN",
        severity="warning",
        rows_checked=100,
        failed_rows=2,
        message="Some optional values are missing",
    )

    result = DatasetQualityResult(
        dataset_name="weather_daily",
        status="WARN",
        row_count=100,
        checks=(check,),
    )

    assert result.dataset_name == "weather_daily"
    assert result.status == "WARN"
    assert result.row_count == 100
    assert len(result.checks) == 1


def test_quality_report():
    executed_at = datetime.now(UTC)

    check = QualityCheckResult(
        check_name="schema",
        dataset_name="weather_daily",
        status="PASS",
        severity="error",
        rows_checked=100,
        failed_rows=0,
        message="Schema is valid",
    )

    dataset_result = DatasetQualityResult(
        dataset_name="weather_daily",
        status="PASS",
        row_count=100,
        checks=(check,),
    )

    report = QualityReport(
        run_id="test-run-001",
        executed_at=executed_at,
        status="PASS",
        dataset_results=(dataset_result,),
        checks=(check,),
    )

    assert report.run_id == "test-run-001"
    assert report.executed_at == executed_at
    assert report.status == "PASS"
    assert len(report.dataset_results) == 1
    assert len(report.checks) == 1
