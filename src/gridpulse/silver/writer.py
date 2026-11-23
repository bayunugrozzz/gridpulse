import os
import tempfile
from pathlib import Path

import polars as pl

from gridpulse.config.loader import resolve_config_path
from gridpulse.silver.models import SilverDatasetResult
from gridpulse.silver.schemas import (
    NATURAL_KEYS,
    SILVER_SCHEMAS,
)


class SilverWriterError(Exception):
    pass


class SilverWriter:
    def __init__(
        self,
        storage_path: str | Path = "data/silver",
    ) -> None:
        self.storage_path = resolve_config_path(storage_path)

    def write_dataset(
        self,
        result: SilverDatasetResult,
    ) -> list[Path]:
        dataset_name = result.dataset_name

        if dataset_name not in SILVER_SCHEMAS:
            raise SilverWriterError(
                f"Unsupported Silver dataset: '{dataset_name}'"
            )

        expected_schema = SILVER_SCHEMAS[dataset_name]
        expected_key = NATURAL_KEYS[dataset_name]

        if result.natural_key != expected_key:
            raise SilverWriterError(
                f"Invalid natural key for '{dataset_name}'"
            )

        dataframe = result.dataframe

        if dataframe.is_empty():
            raise SilverWriterError(
                f"Cannot write empty Silver dataset '{dataset_name}'"
            )

        if dataframe.schema != expected_schema:
            raise SilverWriterError(
                f"Invalid schema for Silver dataset '{dataset_name}'"
            )

        if dataframe.select(
            pl.struct(expected_key).is_duplicated().any()
        ).item():
            raise SilverWriterError(
                f"Duplicate natural keys in '{dataset_name}'"
            )

        date_column = (
            "observation_date"
            if dataset_name == "weather_daily"
            else "date"
        )

        if date_column not in dataframe.columns:
            raise SilverWriterError(
                f"Missing partition date column '{date_column}'"
            )

        if dataframe[date_column].null_count():
            raise SilverWriterError(
                f"Null partition dates in '{dataset_name}'"
            )

        try:
            dataframe = dataframe.with_columns(
                pl.col(date_column).dt.year().alias("_partition_year")
            )

            written_paths = []

            for partition in dataframe.partition_by(
                "_partition_year",
                maintain_order=True,
            ):
                year = partition["_partition_year"][0]

                partition = partition.drop("_partition_year").sort(
                    list(expected_key)
                )

                output_path = (
                    self.storage_path
                    / dataset_name
                    / f"year={year}"
                    / "data.parquet"
                )

                merged = self._merge_partition(
                    output_path=output_path,
                    incoming=partition,
                    dataset_name=dataset_name,
                    natural_key=expected_key,
                )

                self._atomic_write(
                    dataframe=merged,
                    output_path=output_path,
                )

                written_paths.append(output_path)

            return written_paths

        except SilverWriterError:
            raise
        except (OSError, ValueError, pl.exceptions.PolarsError) as exc:
            raise SilverWriterError(
                f"Unable to write Silver dataset '{dataset_name}'"
            ) from exc

    @staticmethod
    def _merge_partition(
        output_path: Path,
        incoming: pl.DataFrame,
        dataset_name: str,
        natural_key: tuple[str, ...],
    ) -> pl.DataFrame:
        if not output_path.exists():
            return incoming.sort(list(natural_key))

        try:
            existing = pl.read_parquet(output_path)
        except (OSError, pl.exceptions.PolarsError) as exc:
            raise SilverWriterError(
                f"Unable to read existing Silver partition "
                f"for '{dataset_name}'"
            ) from exc

        expected_schema = SILVER_SCHEMAS[dataset_name]

        if existing.schema != expected_schema:
            raise SilverWriterError(
                f"Existing Silver partition has invalid schema "
                f"for '{dataset_name}'"
            )

        if existing.select(
            pl.struct(natural_key).is_duplicated().any()
        ).item():
            raise SilverWriterError(
                f"Existing Silver partition contains duplicate "
                f"natural keys for '{dataset_name}'"
            )

        merged = pl.concat(
            [existing, incoming],
            how="vertical",
        )

        return (
            merged.unique(
                subset=list(natural_key),
                keep="last",
                maintain_order=True,
            )
            .sort(list(natural_key))
        )

    @staticmethod
    def _atomic_write(
        dataframe: pl.DataFrame,
        output_path: Path,
    ) -> None:
        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        file_descriptor, temporary_path = tempfile.mkstemp(
            prefix=".silver-",
            suffix=".tmp",
            dir=output_path.parent,
        )
        os.close(file_descriptor)

        try:
            dataframe.write_parquet(
                temporary_path,
                compression="snappy",
            )

            os.replace(
                temporary_path,
                output_path,
            )
        except Exception:
            Path(temporary_path).unlink(missing_ok=True)
            raise
