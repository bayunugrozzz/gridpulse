import polars as pl

from gridpulse.quality.models import QualityCheckResult
from gridpulse.silver.schemas import NATURAL_KEYS

METADATA_COLUMNS = [
    "entity",
    "is_aggregate_entity",
    "is_aggregate_series",
]


def check_generation_emissions_consistency(
    generation: pl.DataFrame,
    emissions: pl.DataFrame,
    severity: str = "error",
    compare_natural_keys: bool = True,
    require_non_aggregate_series: bool = True,
) -> QualityCheckResult:
    natural_keys = list(NATURAL_KEYS["electricity_generation"])
    required_columns = natural_keys + METADATA_COLUMNS

    missing_generation = sorted(
        set(required_columns) - set(generation.columns)
    )
    missing_emissions = sorted(
        set(required_columns) - set(emissions.columns)
    )

    if missing_generation or missing_emissions:
        return QualityCheckResult(
            check_name="generation_emissions_consistency",
            dataset_name=None,
            status="ERROR",
            severity=None,
            rows_checked=generation.height + emissions.height,
            failed_rows=0,
            message="Required columns are missing",
            details={
                "missing_generation_columns": missing_generation,
                "missing_emissions_columns": missing_emissions,
            },
        )

    null_columns = {
        "generation": [
            column
            for column in required_columns
            if generation[column].null_count() > 0
        ],
        "emissions": [
            column
            for column in required_columns
            if emissions[column].null_count() > 0
        ],
    }

    if any(null_columns.values()):
        return QualityCheckResult(
            check_name="generation_emissions_consistency",
            dataset_name=None,
            status="ERROR",
            severity=None,
            rows_checked=generation.height + emissions.height,
            failed_rows=0,
            message="Null values found in consistency columns",
            details={"null_columns": null_columns},
        )

    generation_keys = generation.select(natural_keys).unique()
    emissions_keys = emissions.select(natural_keys).unique()

    generation_only = generation_keys.join(
        emissions_keys,
        on=natural_keys,
        how="anti",
    )
    emissions_only = emissions_keys.join(
        generation_keys,
        on=natural_keys,
        how="anti",
    )

    common_keys = generation_keys.join(
        emissions_keys,
        on=natural_keys,
        how="inner",
    )

    generation_metadata = generation.select(
        natural_keys + METADATA_COLUMNS
    ).unique(subset=natural_keys)

    emissions_metadata = emissions.select(
        natural_keys + METADATA_COLUMNS
    ).unique(subset=natural_keys)

    matched_metadata = generation_metadata.join(
        emissions_metadata,
        on=natural_keys,
        how="inner",
        suffix="_emissions",
    )

    metadata_mismatch = matched_metadata.filter(
        pl.any_horizontal(
            [
                pl.col(column) != pl.col(f"{column}_emissions")
                for column in ["entity", "is_aggregate_entity"]
            ]
        )
    )

    aggregate_generation = (
        generation.filter(pl.col("is_aggregate_series")).height
        if require_non_aggregate_series
        else 0
    )
    aggregate_emissions = (
        emissions.filter(pl.col("is_aggregate_series")).height
        if require_non_aggregate_series
        else 0
    )

    generation_only_count = (
        generation_only.height if compare_natural_keys else 0
    )
    emissions_only_count = (
        emissions_only.height if compare_natural_keys else 0
    )
    metadata_mismatch_count = metadata_mismatch.height

    failed_rows = (
        generation_only_count
        + emissions_only_count
        + metadata_mismatch_count
        + aggregate_generation
        + aggregate_emissions
    )

    has_violation = failed_rows > 0
    status = (
        ("FAIL" if severity == "error" else "WARN")
        if has_violation
        else "PASS"
    )

    return QualityCheckResult(
        check_name="generation_emissions_consistency",
        dataset_name=None,
        status=status,
        severity=severity,
        rows_checked=generation.height + emissions.height,
        failed_rows=failed_rows,
        message=(
            "Generation and emissions datasets are consistent"
            if not has_violation
            else "Generation and emissions consistency violations found"
        ),
        details={
            "compare_natural_keys": compare_natural_keys,
            "generation_only_key_count": generation_only_count,
            "emissions_only_key_count": emissions_only_count,
            "metadata_mismatch_count": metadata_mismatch_count,
            "aggregate_generation_rows": aggregate_generation,
            "aggregate_emissions_rows": aggregate_emissions,
            "common_key_count": common_keys.height,
            "generation_only_key_samples": (
                generation_only.head(10).to_dicts()
                if compare_natural_keys
                else []
            ),
            "emissions_only_key_samples": (
                emissions_only.head(10).to_dicts()
                if compare_natural_keys
                else []
            ),
        },
    )
