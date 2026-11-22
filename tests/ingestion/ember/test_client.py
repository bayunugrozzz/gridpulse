import httpx
import pytest

from gridpulse.config import load_sources_config
from gridpulse.ingestion.ember.client import (
    EmberAPIError,
    EmberClient,
)


@pytest.fixture
def source_config():
    return load_sources_config().sources.ember


@pytest.fixture
def api_key():
    return "test-api-key"


def build_valid_payload(dataset):
    base_record = {
        "entity": "Australia",
        "entity_code": "AUS",
        "is_aggregate_entity": False,
        "date": "2023-01-01",
    }

    records = {
        "electricity-generation": {
            **base_record,
            "series": "Bioenergy",
            "is_aggregate_series": False,
            "generation_twh": 0.02,
            "share_of_generation_pct": 0.08,
        },
        "power-sector-emissions": {
            **base_record,
            "series": "Bioenergy",
            "is_aggregate_series": False,
            "emissions_mtco2": 0.0,
            "share_of_emissions_pct": 0.03,
        },
        "carbon-intensity": {
            **base_record,
            "emissions_intensity_gco2_per_kwh": 574.68,
        },
        "electricity-demand": {
            **base_record,
            "demand_twh": 19.92,
        },
    }

    return {
        "stats": {},
        "data": [records[dataset]],
    }


@pytest.mark.parametrize(
    "dataset",
    [
        "electricity-generation",
        "power-sector-emissions",
        "carbon-intensity",
        "electricity-demand",
    ],
)
def test_fetch_returns_valid_response(
    source_config,
    api_key,
    dataset,
):
    def handler(request):
        assert request.url.params["api_key"] == api_key
        assert request.url.path.endswith(f"/{dataset}/monthly")

        return httpx.Response(
            200,
            json=build_valid_payload(dataset),
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with EmberClient(
            source_config,
            api_key,
            http_client,
        ) as client:
            response = client.fetch(dataset, {})

    assert len(response.data) == 1
    assert response.data[0].entity_code == "AUS"


def test_fetch_retries_after_rate_limit(
    source_config,
    api_key,
):
    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1

        if attempts == 1:
            return httpx.Response(429)

        return httpx.Response(
            200,
            json=build_valid_payload("carbon-intensity"),
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with EmberClient(
            source_config,
            api_key,
            http_client,
        ) as client:
            response = client.fetch("carbon-intensity", {})

    assert attempts == 2
    assert len(response.data) == 1


def test_fetch_retries_after_server_error(
    source_config,
    api_key,
):
    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1

        if attempts == 1:
            return httpx.Response(500)

        return httpx.Response(
            200,
            json=build_valid_payload("electricity-demand"),
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with EmberClient(
            source_config,
            api_key,
            http_client,
        ) as client:
            response = client.fetch("electricity-demand", {})

    assert attempts == 2
    assert len(response.data) == 1


def test_fetch_retries_after_timeout(
    source_config,
    api_key,
):
    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1

        if attempts == 1:
            raise httpx.ReadTimeout("Request timed out")

        return httpx.Response(
            200,
            json=build_valid_payload("electricity-generation"),
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with EmberClient(
            source_config,
            api_key,
            http_client,
        ) as client:
            response = client.fetch(
                "electricity-generation",
                {},
            )

    assert attempts == 2
    assert len(response.data) == 1


def test_fetch_does_not_retry_client_error(
    source_config,
    api_key,
):
    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1
        return httpx.Response(400)

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with EmberClient(
            source_config,
            api_key,
            http_client,
        ) as client:
            with pytest.raises(
                EmberAPIError,
                match="HTTP 400",
            ):
                client.fetch("carbon-intensity", {})

    assert attempts == 1


def test_fetch_rejects_invalid_json(
    source_config,
    api_key,
):
    def handler(request):
        return httpx.Response(
            200,
            content=b"not-json",
            headers={"Content-Type": "application/json"},
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with EmberClient(
            source_config,
            api_key,
            http_client,
        ) as client:
            with pytest.raises(
                EmberAPIError,
                match="invalid JSON",
            ):
                client.fetch("carbon-intensity", {})


def test_fetch_rejects_invalid_response_schema(
    source_config,
    api_key,
):
    def handler(request):
        return httpx.Response(
            200,
            json={"stats": {}, "data": [{"entity": "Australia"}]},
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with EmberClient(
            source_config,
            api_key,
            http_client,
        ) as client:
            with pytest.raises(
                EmberAPIError,
                match="response validation failed",
            ):
                client.fetch("carbon-intensity", {})

@pytest.mark.parametrize(
    "dataset",
    [
        "electricity-generation",
        "power-sector-emissions",
        "carbon-intensity",
        "electricity-demand",
    ],
)
def test_fetch_with_payload_returns_original_response_bytes(
    source_config,
    api_key,
    dataset,
):
    import json

    raw_payload = (
        json.dumps(
            build_valid_payload(dataset),
            ensure_ascii=False,
            indent=2,
        ).encode("utf-8")
    )

    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1

        assert request.url.params["api_key"] == api_key
        assert request.url.path.endswith(f"/{dataset}/monthly")

        return httpx.Response(
            200,
            content=raw_payload,
            headers={"Content-Type": "application/json"},
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as http_client:
        with EmberClient(
            source_config,
            api_key,
            http_client,
        ) as client:
            response, payload = client.fetch_with_payload(dataset, {})

    assert len(response.data) == 1
    assert response.data[0].entity_code == "AUS"
    assert payload == raw_payload
    assert attempts == 1
    assert api_key.encode() not in payload
