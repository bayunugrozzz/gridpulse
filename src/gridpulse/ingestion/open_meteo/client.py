import time
from typing import Any

import httpx
from pydantic import ValidationError

from gridpulse.config.models import OpenMeteoConfig
from gridpulse.ingestion.open_meteo.models import OpenMeteoResponse


class OpenMeteoAPIError(Exception):
    pass


class OpenMeteoClient:
    def __init__(
        self,
        config: OpenMeteoConfig,
        http_client: httpx.Client | None = None,
    ):
        self.config = config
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
        params: dict[str, Any],
    ) -> OpenMeteoResponse:
        response, _ = self.fetch_with_payload(params)
        return response

    def fetch_with_payload(
        self,
        params: dict[str, Any],
    ) -> tuple[OpenMeteoResponse, bytes]:
        for attempt in range(self.config.max_retries + 1):
            try:
                response = self._client.get(
                    str(self.config.base_url),
                    params=params,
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
                    raise OpenMeteoAPIError(
                        "Open-Meteo returned invalid JSON"
                    ) from exc

                try:
                    validated_response = OpenMeteoResponse.model_validate(payload)
                except ValidationError as exc:
                    raise OpenMeteoAPIError(
                        "Open-Meteo response validation failed"
                    ) from exc

                return validated_response, raw_payload

            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                raise OpenMeteoAPIError(
                    f"Open-Meteo request failed with HTTP {status_code}"
                ) from exc

            except httpx.RequestError as exc:
                if attempt >= self.config.max_retries:
                    raise OpenMeteoAPIError(
                        "Open-Meteo request failed after "
                        f"{self.config.max_retries + 1} attempts"
                    ) from exc

                self._wait_before_retry(attempt)

        raise OpenMeteoAPIError("Open-Meteo request failed unexpectedly")

    def _wait_before_retry(self, attempt: int) -> None:
        delay = self.config.retry_backoff_seconds * (2**attempt)
        time.sleep(delay)