import time
from typing import Any

import httpx
from pydantic import ValidationError

from gridpulse.config.models import EmberConfig
from gridpulse.ingestion.ember.models import (
    EmberCarbonIntensityResponse,
    EmberDataset,
    EmberDemandResponse,
    EmberEmissionsResponse,
    EmberGenerationResponse,
)

EmberResponse = (
    EmberGenerationResponse
    | EmberEmissionsResponse
    | EmberCarbonIntensityResponse
    | EmberDemandResponse
)


class EmberAPIError(Exception):
    pass


class EmberClient:
    def __init__(
        self,
        config: EmberConfig,
        api_key: str,
        http_client: httpx.Client | None = None,
    ):
        self.config = config
        self.api_key = api_key
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(timeout=config.timeout_seconds)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def fetch(
        self,
        dataset: EmberDataset,
        params: dict[str, Any],
    ) -> EmberResponse:
        response, _ = self.fetch_with_payload(dataset, params)
        return response

    def fetch_with_payload(
        self,
        dataset: EmberDataset,
        params: dict[str, Any],
    ) -> tuple[EmberResponse, bytes]:
        endpoint = f"{str(self.config.base_url).rstrip('/')}/{dataset}/monthly"

        request_params = {
            **params,
            "api_key": self.api_key,
        }

        for attempt in range(self.config.max_retries + 1):
            try:
                response = self._client.get(
                    endpoint,
                    params=request_params,
                )

                if response.status_code == 429 or response.status_code >= 500:
                    if attempt < self.config.max_retries:
                        self._wait_before_retry(attempt)
                        continue

                response.raise_for_status()

                raw_payload = response.content

                try:
                    payload = response.json()
                except ValueError as exc:
                    raise EmberAPIError("Ember returned invalid JSON") from exc

                try:
                    validated_response = self._validate_response(dataset, payload)
                except ValidationError as exc:
                    raise EmberAPIError(
                        "Ember response validation failed"
                    ) from exc

                return validated_response, raw_payload

            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                raise EmberAPIError(
                    f"Ember request failed with HTTP {status_code}"
                ) from exc

            except httpx.RequestError as exc:
                if attempt >= self.config.max_retries:
                    raise EmberAPIError(
                        "Ember request failed after "
                        f"{self.config.max_retries + 1} attempts"
                    ) from exc

                self._wait_before_retry(attempt)

        raise EmberAPIError("Ember request failed unexpectedly")

    @staticmethod
    def _validate_response(
        dataset: EmberDataset,
        payload: Any,
    ) -> EmberResponse:
        response_models = {
            "electricity-generation": EmberGenerationResponse,
            "power-sector-emissions": EmberEmissionsResponse,
            "carbon-intensity": EmberCarbonIntensityResponse,
            "electricity-demand": EmberDemandResponse,
        }

        return response_models[dataset].model_validate(payload)

    def _wait_before_retry(self, attempt: int) -> None:
        delay = self.config.retry_backoff_seconds * (2**attempt)
        time.sleep(delay)