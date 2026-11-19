from datetime import date
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class OpenMeteoDailyResponse(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)

    time: list[date] = Field(min_length=1)
    temperature_2m_mean: list[float | None]
    temperature_2m_max: list[float | None]
    temperature_2m_min: list[float | None]
    relative_humidity_2m_mean: list[float | None]
    precipitation_sum: list[float | None]
    wind_speed_10m_max: list[float | None]
    shortwave_radiation_sum: list[float | None]
    weather_code: list[int | None]

    @field_validator("time")
    @classmethod
    def validate_unique_dates(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("Daily response contains duplicate dates")
        return value

    @model_validator(mode="after")
    def validate_array_lengths(self):
        expected_length = len(self.time)

        for field_name in (
            "temperature_2m_mean",
            "temperature_2m_max",
            "temperature_2m_min",
            "relative_humidity_2m_mean",
            "precipitation_sum",
            "wind_speed_10m_max",
            "shortwave_radiation_sum",
            "weather_code",
        ):
            values = getattr(self, field_name)

            if len(values) != expected_length:
                raise ValueError(
                    f"{field_name} has {len(values)} values; expected {expected_length}"
                )

        return self


class OpenMeteoResponse(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    generationtime_ms: float = Field(ge=0)
    utc_offset_seconds: int
    timezone: str = Field(min_length=1)
    timezone_abbreviation: str = Field(min_length=1)
    elevation: float
    daily_units: dict[str, str]
    daily: OpenMeteoDailyResponse

    @model_validator(mode="after")
    def validate_daily_units(self):
        required_variables = {
            "time",
            "temperature_2m_mean",
            "temperature_2m_max",
            "temperature_2m_min",
            "relative_humidity_2m_mean",
            "precipitation_sum",
            "wind_speed_10m_max",
            "shortwave_radiation_sum",
            "weather_code",
        }

        missing_variables = required_variables - self.daily_units.keys()

        if missing_variables:
            raise ValueError(f"Missing daily units for: {sorted(missing_variables)}")

        return self


class WeatherLocationMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    location_id: str
    city: str
    country: str
    entity_code: str
    timezone: str
    requested_latitude: float = Field(ge=-90, le=90)
    requested_longitude: float = Field(ge=-180, le=180)


class WeatherIngestionResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    location: WeatherLocationMetadata
    response: OpenMeteoResponse
    status: Literal["success"] = "success"
