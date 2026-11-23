import pytest
from pydantic import ValidationError

from gridpulse.quality.config import (
    DatasetCompletenessConfig,
    NumericRangeConfig,
    QualitySeverityConfig,
    load_quality_config,
)


def test_load_quality_config():
    config = load_quality_config()

    assert config.quality.enabled is True
    assert config.quality.severity.schema_ == "error"
    assert config.quality.severity.timeliness == "warning"
    assert config.quality.timeliness.enforce_analysis_period is True
    assert config.quality.timeliness.enforce_month_start is True


def test_quality_severity_rejects_invalid_value():
    with pytest.raises(ValidationError):
        QualitySeverityConfig(
            schema="critical",
            completeness="error",
            uniqueness="error",
            validity="error",
            timeliness="warning",
            consistency="error",
        )


def test_numeric_range_requires_at_least_one_bound():
    with pytest.raises(ValidationError):
        NumericRangeConfig()


def test_numeric_range_rejects_min_greater_than_max():
    with pytest.raises(ValidationError):
        NumericRangeConfig(min=100, max=10)


def test_completeness_rejects_duplicate_columns():
    with pytest.raises(ValidationError):
        DatasetCompletenessConfig(
            required_columns=["entity_code", "date", "entity_code"],
        )
