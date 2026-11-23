from gridpulse.config.models import (
    EmberConfig,
    LocationsConfig,
    ProjectConfig,
)
from gridpulse.ingestion.ember.models import EmberDataset
from gridpulse.pipeline.date_range import DateRange


def build_request_params(
    source_config: EmberConfig,
    project_config: ProjectConfig,
    locations_config: LocationsConfig,
    dataset: EmberDataset,
    date_range: DateRange | None = None,
) -> dict[str, str]:
    if dataset not in source_config.datasets:
        raise ValueError(f"Dataset {dataset!r} is not enabled in Ember configuration")

    entity_codes = ",".join(
        location.entity_code for location in locations_config.locations
    )

    start_date = (
        date_range.start_date
        if date_range is not None
        else project_config.analysis.start_date
    )
    end_date = (
        date_range.end_date
        if date_range is not None
        else project_config.analysis.end_date
    )

    params = {
        "entity_code": entity_codes,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
    }

    if dataset in {
        "electricity-generation",
        "power-sector-emissions",
    }:
        params["is_aggregate_series"] = "false"

    return params
