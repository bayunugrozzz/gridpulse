from datetime import UTC, datetime
from uuid import uuid4

import polars as pl

from gridpulse.config import load_project_config
from gridpulse.config.models import ProjectConfig
from gridpulse.quality.checks.completeness import check_completeness
from gridpulse.quality.checks.consistency import (
    check_generation_emissions_consistency,
)
from gridpulse.quality.checks.schema import check_schema
from gridpulse.quality.checks.timeliness import check_timeliness
from gridpulse.quality.checks.uniqueness import check_uniqueness
from gridpulse.quality.checks.validity import check_validity
from gridpulse.quality.config import QualityConfig, load_quality_config
from gridpulse.quality.models import (
    DatasetQualityResult,
    QualityCheckResult,
    QualityReport,
)
from gridpulse.silver.schemas import SILVER_SCHEMAS


class QualityValidatorError(Exception):
    pass


class QualityValidator:
    def __init__(
        self,
        project_config: ProjectConfig | None = None,
        quality_config: QualityConfig | None = None,
    ) -> None:
        self.project_config = project_config or load_project_config()
        self.quality_config = quality_config or load_quality_config()

    @staticmethod
    def _resolve_status(
        checks: tuple[QualityCheckResult, ...],
    ) -> str:
        statuses = {check.status for check in checks}

        for status in ("ERROR", "FAIL", "WARN"):
            if status in statuses:
                return status

        return "PASS"

    def _load_dataset(
        self,
        dataset_name: str,
    ) -> pl.DataFrame:
        dataset_path = (
            self.project_config.storage.silver / dataset_name
        )
        parquet_files = sorted(
            dataset_path.glob("year=*/data.parquet")
        )

        if not parquet_files:
            raise FileNotFoundError(
                f"No Silver Parquet files found for '{dataset_name}'"
            )

        return pl.read_parquet(
            [str(path) for path in parquet_files]
        )

    def _build_load_error(
        self,
        dataset_name: str,
        error: Exception,
    ) -> QualityCheckResult:
        return QualityCheckResult(
            check_name="load",
            dataset_name=dataset_name,
            status="ERROR",
            severity=None,
            rows_checked=0,
            failed_rows=0,
            message=f"Unable to load Silver dataset: {error}",
            details={"error_type": type(error).__name__},
        )

    def _validate_dataset(
        self,
        dataset_name: str,
        dataframe: pl.DataFrame,
    ) -> DatasetQualityResult:
        rules = self.quality_config.quality
        severity = rules.severity

        checks = (
            check_schema(
                dataset_name=dataset_name,
                dataframe=dataframe,
                severity=severity.schema_,
            ),
            check_completeness(
                dataset_name=dataset_name,
                dataframe=dataframe,
                required_columns=rules.completeness[
                    dataset_name
                ].required_columns,
                severity=severity.completeness,
            ),
            check_uniqueness(
                dataset_name=dataset_name,
                dataframe=dataframe,
                severity=severity.uniqueness,
            ),
            check_validity(
                dataset_name=dataset_name,
                dataframe=dataframe,
                rules=rules.validity.get(dataset_name, {}),
                severity=severity.validity,
            ),
            check_timeliness(
                dataset_name=dataset_name,
                dataframe=dataframe,
                start_date=self.project_config.analysis.start_date,
                end_date=self.project_config.analysis.end_date,
                enforce_analysis_period=(
                    rules.timeliness.enforce_analysis_period
                ),
                enforce_month_start=(
                    rules.timeliness.enforce_month_start
                ),
                severity=severity.timeliness,
            ),
        )

        return DatasetQualityResult(
            dataset_name=dataset_name,
            status=self._resolve_status(checks),
            row_count=dataframe.height,
            checks=checks,
        )

    def run(self, run_id: str | None = None) -> QualityReport:
        rules = self.quality_config.quality

        if not rules.enabled:
            raise QualityValidatorError(
                "Quality validation is disabled in configs/quality.yml"
            )

        report_run_id = run_id or uuid4().hex
        dataset_results = []
        loaded_data = {}

        for dataset_name in SILVER_SCHEMAS:
            try:
                dataframe = self._load_dataset(dataset_name)
            except Exception as exc:
                load_error = self._build_load_error(
                    dataset_name,
                    exc,
                )
                dataset_results.append(
                    DatasetQualityResult(
                        dataset_name=dataset_name,
                        status="ERROR",
                        row_count=0,
                        checks=(load_error,),
                    )
                )
                continue

            loaded_data[dataset_name] = dataframe
            dataset_results.append(
                self._validate_dataset(
                    dataset_name,
                    dataframe,
                )
            )

        all_checks = [
            check
            for result in dataset_results
            for check in result.checks
        ]

        consistency_config = rules.consistency.generation_emissions

        if consistency_config.enabled:
            consistency_result = (
                check_generation_emissions_consistency(
                    generation=loaded_data.get(
                        "electricity_generation",
                        pl.DataFrame(),
                    ),
                    emissions=loaded_data.get(
                        "power_sector_emissions",
                        pl.DataFrame(),
                    ),
                    severity=rules.severity.consistency,
                    compare_natural_keys=(
                        consistency_config.compare_natural_keys
                    ),
                )
            )
            all_checks.append(consistency_result)

        checks = tuple(all_checks)

        return QualityReport(
            run_id=report_run_id,
            executed_at=datetime.now(UTC),
            status=self._resolve_status(checks),
            dataset_results=tuple(dataset_results),
            checks=checks,
        )
