import httpx
import polars as pl

from gridpulse.config.models import (
    LocationsConfig,
    OpenMeteoConfig,
    ProjectConfig,
)
from gridpulse.ingestion.open_meteo.client import OpenMeteoClient
from gridpulse.ingestion.open_meteo.models import (
    WeatherIngestionResult,
    WeatherLocationMetadata,
)
from gridpulse.ingestion.open_meteo.request import build_request_params
from gridpulse.ingestion.open_meteo.transformer import (
    transform_weather_response,
)
from gridpulse.pipeline.date_range import DateRange


def ingest_weather(
    project_config: ProjectConfig,
    locations_config: LocationsConfig,
    source_config: OpenMeteoConfig,
    date_range: DateRange | None = None,
    http_client: httpx.Client | None = None,
) -> pl.DataFrame:
    dataframe, _ = ingest_weather_with_payload(
        project_config=project_config,
        locations_config=locations_config,
        source_config=source_config,
        date_range=date_range,
        http_client=http_client,
    )

    return dataframe


def ingest_weather_with_payload(
    project_config: ProjectConfig,
    locations_config: LocationsConfig,
    source_config: OpenMeteoConfig,
    date_range: DateRange | None = None,
    http_client: httpx.Client | None = None,
) -> tuple[pl.DataFrame, dict[str, bytes]]:
    frames: list[pl.DataFrame] = []
    raw_payloads: dict[str, bytes] = {}

    with OpenMeteoClient(
        config=source_config,
        http_client=http_client,
    ) as client:
        for location in locations_config.locations:
            params = build_request_params(
                source_config=source_config,
                project_config=project_config,
                location=location,
                date_range=date_range,
            )

            response, raw_payload = client.fetch_with_payload(params)

            location_metadata = WeatherLocationMetadata(
                location_id=location.location_id,
                city=location.city,
                country=location.country,
                entity_code=location.entity_code,
                timezone=location.timezone,
                requested_latitude=location.latitude,
                requested_longitude=location.longitude,
            )

            result = WeatherIngestionResult(
                location=location_metadata,
                response=response,
            )

            frames.append(transform_weather_response(result))
            raw_payloads[location.location_id] = raw_payload

    return pl.concat(frames, how="vertical"), raw_payloads
