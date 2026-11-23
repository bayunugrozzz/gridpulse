import polars as pl
from pydantic import ValidationError

from gridpulse.config.models import LocationsConfig
from gridpulse.ingestion.ember.models import (
    EmberCarbonIntensityResponse,
    EmberDataset,
    EmberDemandResponse,
    EmberEmissionsResponse,
    EmberGenerationResponse,
)
from gridpulse.ingestion.ember.transformer import (
    transform_ember_response,
)
from gridpulse.ingestion.open_meteo.models import (
    OpenMeteoResponse,
    WeatherIngestionResult,
    WeatherLocationMetadata,
)
from gridpulse.ingestion.open_meteo.transformer import (
    transform_weather_response,
)
from gridpulse.silver.models import (
    SilverDatasetResult,
    SilverRunResult,
)
from gridpulse.silver.schemas import (
    NATURAL_KEYS,
    SILVER_SCHEMAS,
)


class SilverTransformerError(Exception):
    pass


class SilverTransformer:
    def __init__(
        self,
        locations_config: LocationsConfig,
    ) -> None:
        self.locations_config = locations_config

    def transform_weather(
        self,
        payloads: dict[str, bytes],
    ) -> SilverDatasetResult:
        expected_location_ids = {
            location.location_id
            for location in self.locations_config.locations
        }
        actual_location_ids = set(payloads)

        if actual_location_ids != expected_location_ids:
            raise SilverTransformerError(
                "Weather payload locations do not match configuration: "
                f"missing={sorted(expected_location_ids - actual_location_ids)}, "
                f"extra={sorted(actual_location_ids - expected_location_ids)}"
            )

        dataframes = []

        try:
            for location in self.locations_config.locations:
                response = OpenMeteoResponse.model_validate_json(
                    payloads[location.location_id]
                )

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

                dataframes.append(
                    transform_weather_response(result)
                )

            dataframe = pl.concat(dataframes, how="vertical")

            return self._build_dataset_result(
                dataset_name="weather_daily",
                dataframe=dataframe,
            )

        except (
            KeyError,
            ValidationError,
            ValueError,
            pl.exceptions.PolarsError,
        ) as exc:
            raise SilverTransformerError(
                "Unable to transform Open-Meteo Bronze payloads"
            ) from exc

    def transform_ember(
        self,
        payloads: dict[EmberDataset, bytes],
        run_id: str,
    ) -> SilverRunResult:
        if not run_id.strip():
            raise SilverTransformerError("run_id must not be empty")

        if not payloads:
            raise SilverTransformerError(
                "At least one Ember payload is required"
            )

        dataset_mapping = {
            "electricity-generation": (
                "electricity_generation",
                EmberGenerationResponse,
            ),
            "power-sector-emissions": (
                "power_sector_emissions",
                EmberEmissionsResponse,
            ),
            "carbon-intensity": (
                "carbon_intensity",
                EmberCarbonIntensityResponse,
            ),
            "electricity-demand": (
                "electricity_demand",
                EmberDemandResponse,
            ),
        }

        results = {}

        for source_name, payload in payloads.items():
            try:
                dataset_name, response_model = dataset_mapping[source_name]
                response = response_model.model_validate_json(payload)
                dataframe = transform_ember_response(response)

                results[dataset_name] = self._build_dataset_result(
                    dataset_name=dataset_name,
                    dataframe=dataframe,
                )

            except (
                KeyError,
                ValidationError,
                ValueError,
                pl.exceptions.PolarsError,
            ) as exc:
                raise SilverTransformerError(
                    f"Unable to transform Ember dataset '{source_name}'"
                ) from exc

        return SilverRunResult(
            run_id=run_id,
            datasets=results,
        )

    @staticmethod
    def _build_dataset_result(
        dataset_name: str,
        dataframe: pl.DataFrame,
    ) -> SilverDatasetResult:
        expected_schema = SILVER_SCHEMAS[dataset_name]
        natural_key = NATURAL_KEYS[dataset_name]

        actual_columns = set(dataframe.columns)
        expected_columns = set(expected_schema.names())

        missing_columns = expected_columns - actual_columns
        extra_columns = actual_columns - expected_columns

        if missing_columns or extra_columns:
            raise SilverTransformerError(
                f"Invalid columns for '{dataset_name}': "
                f"missing={sorted(missing_columns)}, "
                f"extra={sorted(extra_columns)}"
            )

        dataframe = dataframe.select(expected_schema.names()).cast(
            expected_schema
        )

        string_columns = [
            column
            for column, dtype in expected_schema.items()
            if dtype == pl.String
        ]

        if string_columns:
            dataframe = dataframe.with_columns(
                pl.col(column).str.strip_chars()
                for column in string_columns
            )

        for column in string_columns:
            invalid_values = dataframe.filter(
                pl.col(column).is_null() | (pl.col(column) == "")
            )

            if invalid_values.height:
                raise SilverTransformerError(
                    f"Null or empty string values found in "
                    f"'{dataset_name}.{column}'"
                )

        for column in natural_key:
            if dataframe[column].null_count():
                raise SilverTransformerError(
                    f"Null natural key values found in "
                    f"'{dataset_name}.{column}'"
                )

        if dataframe.select(
            pl.struct(natural_key).is_duplicated().any()
        ).item():
            raise SilverTransformerError(
                f"Duplicate natural keys found in '{dataset_name}'"
            )

        dataframe = dataframe.sort(list(natural_key))

        return SilverDatasetResult(
            dataset_name=dataset_name,
            dataframe=dataframe,
            natural_key=natural_key,
        )
