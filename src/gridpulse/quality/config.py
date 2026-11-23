from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from gridpulse.config.loader import load_config

DatasetName = Literal[
    "weather_daily",
    "electricity_generation",
    "power_sector_emissions",
    "carbon_intensity",
    "electricity_demand",
]

Severity = Literal["error", "warning"]


class QualitySeverityConfig(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        populate_by_name=True,
    )

    schema_: Severity = Field(alias="schema")
    completeness: Severity
    uniqueness: Severity
    validity: Severity
    timeliness: Severity
    consistency: Severity


class DatasetCompletenessConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    required_columns: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_columns(self):
        if len(self.required_columns) != len(set(self.required_columns)):
            raise ValueError("required_columns must contain unique values")
        return self


class NumericRangeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    min: float | None = None
    max: float | None = None
    exclude_when: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_range(self):
        if self.min is None and self.max is None:
            raise ValueError("At least one of min or max must be defined")

        if (
            self.min is not None
            and self.max is not None
            and self.min > self.max
        ):
            raise ValueError("min must not be greater than max")

        if any(
            not column.strip() or not value.strip()
            for column, value in self.exclude_when.items()
        ):
            raise ValueError("exclude_when keys and values must not be empty")

        return self


class QualityTimelinessConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    enforce_analysis_period: bool
    enforce_month_start: bool


class GenerationEmissionsConsistencyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    enabled: bool
    compare_natural_keys: bool


class QualityConsistencyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    generation_emissions: GenerationEmissionsConsistencyConfig


class QualityRulesConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    enabled: bool
    severity: QualitySeverityConfig
    completeness: dict[DatasetName, DatasetCompletenessConfig]
    validity: dict[DatasetName, dict[str, NumericRangeConfig]]
    timeliness: QualityTimelinessConfig
    consistency: QualityConsistencyConfig


class QualityConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    quality: QualityRulesConfig


def load_quality_config(
    config_path: str = "configs/quality.yml",
) -> QualityConfig:
    return load_config(config_path, QualityConfig)
