from gridpulse.config.models import (
    EmberConfig,
    LocationsConfig,
    ProjectConfig,
)
from gridpulse.ingestion.ember.models import EmberDataset


def build_request_params(
    source_config: EmberConfig,
    project_config: ProjectConfig,
    locations_config: LocationsConfig,
    dataset: EmberDataset,
) -> dict[str, str]:
    if dataset not in source_config.datasets:
        raise ValueError(f"Dataset {dataset!r} is not enabled in Ember configuration")

    entity_codes = ",".join(
        location.entity_code for location in locations_config.locations
    )

    params = {
        "entity_code": entity_codes,
        "start_date": project_config.analysis.start_date.isoformat(),
        "end_date": project_config.analysis.end_date.isoformat(),
    }

    if dataset in {
        "electricity-generation",
        "power-sector-emissions",
    }:
        params["is_aggregate_series"] = "false"

    return params
