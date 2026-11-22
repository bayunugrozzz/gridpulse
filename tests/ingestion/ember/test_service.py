import json

import httpx

from gridpulse.config import (
    load_locations_config,
    load_project_config,
    load_sources_config,
)
from gridpulse.ingestion.ember.service import (
    ingest_ember,
    ingest_ember_with_payload,
)


def build_api_response(dataset: str, entity_codes: list[str]) -> dict:
    records = []

    for entity_code in entity_codes:
        base = {
            "entity": entity_code,
            "entity_code": entity_code,
            "is_aggregate_entity": False,
            "date": "2025-12-01",
        }

        if dataset == "electricity-generation":
            records.append(
                {
                    **base,
                    "series": "Solar",
                    "is_aggregate_series": False,
                    "generation_twh": 1.5,
                    "share_of_generation_pct": 25.0,
                }
            )

        elif dataset == "power-sector-emissions":
            records.append(
                {
                    **base,
                    "series": "Solar",
                    "is_aggregate_series": False,
                    "emissions_mtco2": 0.5,
                    "share_of_emissions_pct": 10.0,
                }
            )

        elif dataset == "carbon-intensity":
            records.append(
                {
                    **base,
                    "emissions_intensity_gco2_per_kwh": 450.0,
                }
            )

        elif dataset == "electricity-demand":
            records.append(
                {
                    **base,
                    "demand_twh": 12.5,
                }
            )

    return {"stats": {}, "data": records}


def test_ingest_ember_integrates_all_datasets():
    project_config = load_project_config()
    locations_config = load_locations_config()
    sources_config = load_sources_config()
    source_config = sources_config.sources.ember

    captured_requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        params = request.url.params

        captured_requests.append(
            {
                "path": request.url.path,
                "params": {
                    key: value for key, value in params.items() if key != "api_key"
                },
            }
        )

        dataset = request.url.path.split("/")[-2]
        entity_codes = params["entity_code"].split(",")

        return httpx.Response(
            status_code=200,
            json=build_api_response(dataset, entity_codes),
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        datasets = ingest_ember(
            project_config=project_config,
            locations_config=locations_config,
            source_config=source_config,
            api_key="test-api-key",
            http_client=http_client,
        )

    expected_datasets = {
        "electricity-generation",
        "power-sector-emissions",
        "carbon-intensity",
        "electricity-demand",
    }

    expected_entity_codes = {
        location.entity_code for location in locations_config.locations
    }

    assert set(datasets) == expected_datasets
    assert len(captured_requests) == len(expected_datasets)

    for _dataset, df in datasets.items():
        assert df.height == len(locations_config.locations)
        assert set(df["entity_code"].to_list()) == expected_entity_codes
        assert df["date"].min().isoformat() == "2025-12-01"
        assert df["date"].max().isoformat() == "2025-12-01"

    for request in captured_requests:
        params = request["params"]
        dataset = request["path"].split("/")[-2]

        assert params["entity_code"] == "THA,PHL,AUS,DEU"
        assert params["start_date"] == (project_config.analysis.start_date.isoformat())
        assert params["end_date"] == (project_config.analysis.end_date.isoformat())

        if dataset in {
            "electricity-generation",
            "power-sector-emissions",
        }:
            assert params["is_aggregate_series"] == "false"
        else:
            assert "is_aggregate_series" not in params


def test_ingest_ember_only_processes_enabled_datasets():
    project_config = load_project_config()
    locations_config = load_locations_config()
    sources_config = load_sources_config()

    source_config = sources_config.sources.ember.model_copy(
        update={"datasets": ["carbon-intensity"]}
    )

    captured_requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request.url.path)

        return httpx.Response(
            status_code=200,
            json=build_api_response(
                "carbon-intensity",
                request.url.params["entity_code"].split(","),
            ),
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        datasets = ingest_ember(
            project_config=project_config,
            locations_config=locations_config,
            source_config=source_config,
            api_key="test-api-key",
            http_client=http_client,
        )

    assert set(datasets) == {"carbon-intensity"}
    assert len(captured_requests) == 1
    assert captured_requests[0].endswith("/carbon-intensity/monthly")


def test_ingest_ember_with_payload_returns_raw_payloads():
    project_config = load_project_config()
    locations_config = load_locations_config()
    sources_config = load_sources_config()
    source_config = sources_config.sources.ember

    captured_requests = []
    expected_payloads = {}

    def handler(request: httpx.Request) -> httpx.Response:
        dataset = request.url.path.split("/")[-2]
        entity_codes = request.url.params["entity_code"].split(",")

        captured_requests.append(dataset)

        response = httpx.Response(
            status_code=200,
            json=build_api_response(dataset, entity_codes),
        )

        expected_payloads[dataset] = response.content

        return response

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        datasets, raw_payloads = ingest_ember_with_payload(
            project_config=project_config,
            locations_config=locations_config,
            source_config=source_config,
            api_key="test-api-key",
            http_client=http_client,
        )

    expected_datasets = {
        "electricity-generation",
        "power-sector-emissions",
        "carbon-intensity",
        "electricity-demand",
    }

    assert set(datasets) == expected_datasets
    assert set(raw_payloads) == expected_datasets
    assert len(captured_requests) == len(expected_datasets)

    for dataset, raw_payload in raw_payloads.items():
        assert raw_payload == expected_payloads[dataset]
        assert b"test-api-key" not in raw_payload

        payload = json.loads(raw_payload)

        assert len(payload["data"]) == len(locations_config.locations)
        assert payload["data"][0]["date"] == "2025-12-01"
