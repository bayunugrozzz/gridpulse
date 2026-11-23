from dataclasses import dataclass, field
from pathlib import Path

import polars as pl


@dataclass(frozen=True)
class SilverDatasetResult:
    dataset_name: str
    dataframe: pl.DataFrame
    natural_key: tuple[str, ...]

    @property
    def row_count(self) -> int:
        return self.dataframe.height


@dataclass(frozen=True)
class SilverRunResult:
    run_id: str
    datasets: dict[str, SilverDatasetResult]
    written_paths: dict[str, list[Path]] = field(default_factory=dict)

    @property
    def total_rows(self) -> int:
        return sum(
            dataset.row_count
            for dataset in self.datasets.values()
        )
