from datetime import date

import polars as pl
import pytest

from gridpulse.config.models import (
    AnalysisConfig,
    ArchitectureConfig,
    LoggingConfig,
    ProjectConfig,
    ProjectMetadata,
    StorageConfig,
)
from gridpulse.quality.config import (
    DatasetCompletenessConfig,
    GenerationEmissionsConsistencyConfig,
    QualityConfig,
    QualityConsistencyConfig,
    QualityRulesConfig,
    QualitySeverityConfig,
    QualityTimelinessConfig,
)
from gridpulse.quality.validator import QualityValidator
from gridpulse.silver.schemas import SILVER_SCHEMAS

DATASET_NAMES = list(SILVER_SCHEMAS)


@pytest.fixture
def project_config(tmp_path):
    return ProjectConfig(
        project=ProjectMetadata(
            name="gridpulse",
            version="0.1.0",
            environment="testing",
        ),
        analysis=AnalysisConfig(
            start_date=date(2023, 1, 1),
            end_date=date(2023, 1, 1),
        ),
        architecture=ArchitectureConfig(
            layers=["bronze", "silver", "gold"],
        ),
        storage=StorageConfig(
            bronze=tmp_path / "bronze",
            silver=tmp_path / "silver",
            gold=tmp_path / "gold",
            metadata=tmp_path / "metadata",
        ),
        logging=LoggingConfig(
            level="INFO",
            directory=tmp_path / "logs",
        ),
    )


@pytest.fixture
def quality_config():
    required_columns = {
        "weather_daily": [
            "location_id",
            "city",
            "country",
            "entity_code",
            "timezone",
            "observation_date",
        ],
        "electricity_generation": [
            "entity",
            "entity_code",
            "date",
            "series",
            "generation_twh",
            "share_of_generation_pct",
        ],
        "power_sector_emissions": [
            "entity",
            "entity_code",
            "date",
            "series",
            "emissions_mtco2",
            "share_of_emissions_pct",
        ],
        "carbon_intensity": [
            "entity",
            "entity_code",
            "date",
            "emissions_intensity_gco2_per_kwh",
        ],
        "electricity_demand": [
            "entity",
            "entity_code",
            "date",
            "demand_twh",
        ],
    }

    return QualityConfig(
        quality=QualityRulesConfig(
            enabled=True,
            severity=QualitySeverityConfig(
                **{
                    "schema": "error",
                    "completeness": "error",
                    "uniqueness": "error",
                    "validity": "error",
                    "timeliness": "warning",
                    "consistency": "error",
                }
            ),
            completeness={
                name: DatasetCompletenessConfig(
                    required_columns=columns,
                )
                for name, columns in required_columns.items()
            },
            validity={
                name: {}
                for name in DATASET_NAMES
            },
            timeliness=QualityTimelinessConfig(
                enforce_analysis_period=True,
                enforce_month_start=True,
            ),
            consistency=QualityConsistencyConfig(
                generation_emissions=GenerationEmissionsConsistencyConfig(
                    enabled=True,
                    compare_natural_keys=True,
                )
            ),
        )
    )


def build_valid_dataframe(dataset_name):
    schema = SILVER_SCHEMAS[dataset_name]

    if dataset_name == "weather_daily":
        values = {
            "location_id": ["bangkok"],
            "city": ["Bangkok"],
            "country": ["Thailand"],
            "entity_code": ["THA"],
            "timezone": ["Asia/Bangkok"],
            "requested_latitude": [13.7563],
            "requested_longitude": [100.5018],
            "latitude": [13.743409],
            "longitude": [100.495865],
            "elevation": [4.0],
            "observation_date": [date(2023, 1, 1)],
            "temperature_2m_mean": [28.0],
            "temperature_2m_max": [32.0],
            "temperature_2m_min": [24.0],
            "relative_humidity_2m_mean": [75.0],
            "precipitation_sum": [0.0],
            "wind_speed_10m_max": [12.0],
            "shortwave_radiation_sum": [18.0],
            "weather_code": [1],
        }
    elif dataset_name in (
        "electricity_generation",
        "power_sector_emissions",
    ):
        values = {
            "entity": ["Thailand"],
            "entity_code": ["THA"],
            "is_aggregate_entity": [False],
            "date": [date(2023, 1, 1)],
            "series": ["Coal"],
            "is_aggregate_series": [False],
            (
                "generation_twh"
                if dataset_name == "electricity_generation"
                else "emissions_mtco2"
            ): [10.0],
            (
                "share_of_generation_pct"
                if dataset_name == "electricity_generation"
                else "share_of_emissions_pct"
            ): [40.0],
        }
    elif dataset_name == "carbon_intensity":
        values = {
            "entity": ["Thailand"],
            "entity_code": ["THA"],
            "is_aggregate_entity": [False],
            "date": [date(2023, 1, 1)],
            "emissions_intensity_gco2_per_kwh": [450.0],
        }
    else:
        values = {
            "entity": ["Thailand"],
            "entity_code": ["THA"],
            "is_aggregate_entity": [False],
            "date": [date(2023, 1, 1)],
            "demand_twh": [20.0],
        }

    return pl.DataFrame(values).cast(schema)


def write_silver_datasets(silver_path):
    for dataset_name in DATASET_NAMES:
        dataframe = build_valid_dataframe(dataset_name)
        output_path = (
            silver_path
            / dataset_name
            / "year=2023"
            / "data.parquet"
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        dataframe.write_parquet(output_path)


def test_validator_returns_passing_report(
    project_config,
    quality_config,
):
    write_silver_datasets(project_config.storage.silver)

    report = QualityValidator(
        project_config=project_config,
        quality_config=quality_config,
    ).run(run_id="test-run-001")

    assert report.run_id == "test-run-001"
    assert report.status == "PASS"
    assert len(report.dataset_results) == 5
    assert len(report.checks) == 26
    assert all(
        result.status == "PASS"
        for result in report.dataset_results
    )
    assert report.executed_at.tzinfo is not None


def test_validator_returns_error_for_missing_dataset(
    project_config,
    quality_config,
):
    write_silver_datasets(project_config.storage.silver)

    missing_path = (
        project_config.storage.silver
        / "electricity_demand"
    )

    for path in missing_path.glob("**/*"):
        if path.is_file():
            path.unlink()

    report = QualityValidator(
        project_config=project_config,
        quality_config=quality_config,
    ).run()

    demand_result = next(
        result
        for result in report.dataset_results
        if result.dataset_name == "electricity_demand"
    )

    assert report.status == "ERROR"
    assert demand_result.status == "ERROR"
    assert demand_result.checks[0].check_name == "load"
    assert len(report.dataset_results) == 5


def test_validator_preserves_silver_files(
    project_config,
    quality_config,
):
    write_silver_datasets(project_config.storage.silver)

    parquet_files = sorted(
        project_config.storage.silver.glob(
            "*/year=*/data.parquet"
        )
    )

    before = {
        path: path.read_bytes()
        for path in parquet_files
    }

    QualityValidator(
        project_config=project_config,
        quality_config=quality_config,
    ).run()

    after = {
        path: path.read_bytes()
        for path in parquet_files
    }

    assert before == after


def test_validator_uses_configured_run_id(
    project_config,
    quality_config,
):
    write_silver_datasets(project_config.storage.silver)

    report = QualityValidator(
        project_config=project_config,
        quality_config=quality_config,
    ).run(run_id="custom-run-id")

    assert report.run_id == "custom-run-id"


def test_validator_rejects_disabled_quality_checks(
    project_config,
    quality_config,
):
    disabled_config = quality_config.model_copy(
        update={
            "quality": quality_config.quality.model_copy(
                update={"enabled": False}
            )
        }
    )

    with pytest.raises(
        Exception,
        match="Quality validation is disabled",
    ):
        QualityValidator(
            project_config=project_config,
            quality_config=disabled_config,
        ).run()
