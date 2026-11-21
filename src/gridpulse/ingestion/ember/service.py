import httpx
import polars as pl

from gridpulse.config.models import (
    EmberConfig,
    LocationsConfig,
    ProjectConfig,
)
from gridpulse.ingestion.ember.client import EmberClient
from gridpulse.ingestion.ember.models import EmberDataset
from gridpulse.ingestion.ember.request import build_request_params
from gridpulse.ingestion.ember.transformer import (
    transform_ember_response,
)


def ingest_ember(
    project_config: ProjectConfig,
    locations_config: LocationsConfig,
    source_config: EmberConfig,
    api_key: str,
    http_client: httpx.Client | None = None,
) -> dict[EmberDataset, pl.DataFrame]:
    datasets: dict[EmberDataset, pl.DataFrame] = {}

    with EmberClient(
        config=source_config,
        api_key=api_key,
        http_client=http_client,
    ) as client:
        for dataset in source_config.datasets:
            params = build_request_params(
                source_config=source_config,
                project_config=project_config,
                locations_config=locations_config,
                dataset=dataset,
            )

            response = client.fetch(dataset, params)
            datasets[dataset] = transform_ember_response(response)

    return datasets
