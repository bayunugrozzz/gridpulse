from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EmberRecordBase(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)

    entity: str = Field(min_length=1)
    entity_code: str = Field(min_length=3, max_length=3)
    is_aggregate_entity: bool
    date: date


class EmberGenerationRecord(EmberRecordBase):
    series: str = Field(min_length=1)
    is_aggregate_series: bool
    generation_twh: float
    share_of_generation_pct: float


class EmberEmissionsRecord(EmberRecordBase):
    series: str = Field(min_length=1)
    is_aggregate_series: bool
    emissions_mtco2: float
    share_of_emissions_pct: float


class EmberCarbonIntensityRecord(EmberRecordBase):
    emissions_intensity_gco2_per_kwh: float


class EmberDemandRecord(EmberRecordBase):
    demand_twh: float


class EmberGenerationResponse(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)

    stats: dict
    data: list[EmberGenerationRecord] = Field(min_length=1)


class EmberEmissionsResponse(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)

    stats: dict
    data: list[EmberEmissionsRecord] = Field(min_length=1)


class EmberCarbonIntensityResponse(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)

    stats: dict
    data: list[EmberCarbonIntensityRecord] = Field(min_length=1)


class EmberDemandResponse(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)

    stats: dict
    data: list[EmberDemandRecord] = Field(min_length=1)


EmberDataset = Literal[
    "electricity-generation",
    "power-sector-emissions",
    "carbon-intensity",
    "electricity-demand",
]
