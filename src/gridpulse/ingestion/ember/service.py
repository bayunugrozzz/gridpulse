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
from gridpulse.pipeline.date_range import DateRange


def ingest_ember(
    project_config: ProjectConfig,
    locations_config: LocationsConfig,
    source_config: EmberConfig,
    api_key: str,
    date_range: DateRange | None = None,
    http_client: httpx.Client | None = None,
    date_ranges: dict[EmberDataset, DateRange] | None = None,
) -> dict[EmberDataset, pl.DataFrame]:
    datasets, _ = ingest_ember_with_payload(
        project_config=project_config,
        locations_config=locations_config,
        source_config=source_config,
        api_key=api_key,
        date_range=date_range,
        http_client=http_client,
        date_ranges=date_ranges,
    )

    return datasets


def ingest_ember_with_payload(
    project_config: ProjectConfig,
    locations_config: LocationsConfig,
    source_config: EmberConfig,
    api_key: str,
    date_range: DateRange | None = None,
    http_client: httpx.Client | None = None,
    date_ranges: dict[EmberDataset, DateRange] | None = None,
) -> tuple[dict[EmberDataset, pl.DataFrame], dict[EmberDataset, bytes]]:
    datasets: dict[EmberDataset, pl.DataFrame] = {}
    raw_payloads: dict[EmberDataset, bytes] = {}

    with EmberClient(
        config=source_config,
        api_key=api_key,
        http_client=http_client,
    ) as client:
        for dataset in source_config.datasets:
            dataset_date_range = (
                date_ranges.get(dataset, date_range)
                if date_ranges is not None
                else date_range
            )

            params = build_request_params(
                source_config=source_config,
                project_config=project_config,
                locations_config=locations_config,
                dataset=dataset,
                date_range=dataset_date_range,
            )

            response, raw_payload = client.fetch_with_payload(
                dataset,
                params,
            )

            datasets[dataset] = transform_ember_response(response)
            raw_payloads[dataset] = raw_payload

    return datasets, raw_payloads