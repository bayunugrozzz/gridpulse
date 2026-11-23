from datetime import date
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class ProjectMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    version: str = Field(min_length=1)
    environment: Literal["development", "testing", "production"]


class AnalysisConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    start_date: date
    end_date: date

    @model_validator(mode="after")
    def validate_date_range(self):
        if self.start_date > self.end_date:
            raise ValueError("start_date must not be after end_date")
        return self


class ArchitectureConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    layers: list[Literal["bronze", "silver", "gold"]]

    @field_validator("layers")
    @classmethod
    def validate_layers(cls, value):
        if value != ["bronze", "silver", "gold"]:
            raise ValueError(
                "layers must contain bronze, silver, and gold in that order"
            )
        return value


class StorageConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    bronze: Path
    silver: Path
    gold: Path
    metadata: Path


class LoggingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    directory: Path


class ProjectConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    project: ProjectMetadata
    analysis: AnalysisConfig
    architecture: ArchitectureConfig
    storage: StorageConfig
    logging: LoggingConfig


class LocationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    location_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    city: str = Field(min_length=1)
    country: str = Field(min_length=1)
    entity_code: str = Field(pattern=r"^[A-Z]{3}$")
    timezone: str = Field(min_length=1)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"Invalid IANA timezone: {value}") from exc
        return value


class LocationsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    locations: list[LocationConfig] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_locations(self):
        location_ids = [item.location_id for item in self.locations]
        entity_codes = [item.entity_code for item in self.locations]

        if len(location_ids) != len(set(location_ids)):
            raise ValueError("location_id values must be unique")

        if len(entity_codes) != len(set(entity_codes)):
            raise ValueError("entity_code values must be unique")

        return self


class OpenMeteoConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    base_url: AnyHttpUrl
    timeout_seconds: float = Field(gt=0)
    max_retries: int = Field(ge=0)
    retry_backoff_seconds: float = Field(ge=0)
    daily_variables: list[
        Literal[
            "temperature_2m_mean",
            "temperature_2m_max",
            "temperature_2m_min",
            "relative_humidity_2m_mean",
            "precipitation_sum",
            "wind_speed_10m_max",
            "shortwave_radiation_sum",
            "weather_code",
        ]
    ] = Field(min_length=1)

    @field_validator("daily_variables")
    @classmethod
    def validate_unique_variables(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("daily_variables must contain unique values")
        return value


class EmberConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    base_url: AnyHttpUrl
    timeout_seconds: float = Field(gt=0)
    max_retries: int = Field(ge=0)
    retry_backoff_seconds: float = Field(ge=0)
    datasets: list[
        Literal[
            "electricity-generation",
            "power-sector-emissions",
            "carbon-intensity",
            "electricity-demand",
        ]
    ] = Field(min_length=1)

    @field_validator("datasets")
    @classmethod
    def validate_unique_datasets(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("datasets must contain unique values")
        return value

class IncrementalConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    enabled: bool = True
    open_meteo_lookback_days: int = Field(default=7, ge=1)
    ember_lookback_months: int = Field(default=3, ge=1)


class SourceDefinitions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    open_meteo: OpenMeteoConfig
    ember: EmberConfig


class SourcesConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sources: SourceDefinitions
    incremental: IncrementalConfig = Field(
        default_factory=IncrementalConfig
    )