import polars as pl

from gridpulse.ingestion.ember.models import (
    EmberCarbonIntensityResponse,
    EmberDemandResponse,
    EmberEmissionsResponse,
    EmberGenerationResponse,
)


def transform_ember_response(
    response: (
        EmberGenerationResponse
        | EmberEmissionsResponse
        | EmberCarbonIntensityResponse
        | EmberDemandResponse
    ),
) -> pl.DataFrame:
    if isinstance(response, EmberGenerationResponse):
        records = [
            {
                "entity": record.entity,
                "entity_code": record.entity_code,
                "is_aggregate_entity": record.is_aggregate_entity,
                "date": record.date,
                "series": record.series,
                "is_aggregate_series": record.is_aggregate_series,
                "generation_twh": record.generation_twh,
                "share_of_generation_pct": record.share_of_generation_pct,
            }
            for record in response.data
        ]

    elif isinstance(response, EmberEmissionsResponse):
        records = [
            {
                "entity": record.entity,
                "entity_code": record.entity_code,
                "is_aggregate_entity": record.is_aggregate_entity,
                "date": record.date,
                "series": record.series,
                "is_aggregate_series": record.is_aggregate_series,
                "emissions_mtco2": record.emissions_mtco2,
                "share_of_emissions_pct": record.share_of_emissions_pct,
            }
            for record in response.data
        ]

    elif isinstance(response, EmberCarbonIntensityResponse):
        records = [
            {
                "entity": record.entity,
                "entity_code": record.entity_code,
                "is_aggregate_entity": record.is_aggregate_entity,
                "date": record.date,
                "emissions_intensity_gco2_per_kwh": (
                    record.emissions_intensity_gco2_per_kwh
                ),
            }
            for record in response.data
        ]

    elif isinstance(response, EmberDemandResponse):
        records = [
            {
                "entity": record.entity,
                "entity_code": record.entity_code,
                "is_aggregate_entity": record.is_aggregate_entity,
                "date": record.date,
                "demand_twh": record.demand_twh,
            }
            for record in response.data
        ]

    else:
        raise TypeError(f"Unsupported Ember response type: {type(response).__name__}")

    return pl.DataFrame(records)
