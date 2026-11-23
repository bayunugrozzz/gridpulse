from datetime import date

import polars as pl
import pyarrow.parquet as pq
import pytest

from gridpulse.silver.models import SilverDatasetResult
from gridpulse.silver.schemas import (
    NATURAL_KEYS,
    SILVER_SCHEMAS,
)
from gridpulse.silver.writer import (
    SilverWriter,
    SilverWriterError,
)


def build_weather_result(rows):
    dataframe = pl.DataFrame(
        rows,
        schema=SILVER_SCHEMAS["weather_daily"],
    )

    return SilverDatasetResult(
        dataset_name="weather_daily",
        dataframe=dataframe,
        natural_key=NATURAL_KEYS["weather_daily"],
    )


def build_weather_row(
    observation_date,
    temperature,
    location_id="bangkok",
):
    return {
        "location_id": location_id,
        "city": "Bangkok",
        "country": "Thailand",
        "entity_code": "THA",
        "timezone": "Asia/Bangkok",
        "requested_latitude": 13.7563,
        "requested_longitude": 100.5018,
        "latitude": 13.743409,
        "longitude": 100.495865,
        "elevation": 4.0,
        "observation_date": observation_date,
        "temperature_2m_mean": temperature,
        "temperature_2m_max": temperature + 2,
        "temperature_2m_min": temperature - 2,
        "relative_humidity_2m_mean": 70.0,
        "precipitation_sum": 1.5,
        "wind_speed_10m_max": 12.0,
        "shortwave_radiation_sum": 18.0,
        "weather_code": 3,
    }


def test_write_dataset_creates_year_partitions(tmp_path):
    writer = SilverWriter(tmp_path / "silver")

    result = build_weather_result(
        [
            build_weather_row(date(2023, 1, 1), 28.0),
            build_weather_row(date(2024, 1, 1), 29.0),
        ]
    )

    paths = writer.write_dataset(result)

    assert len(paths) == 2
    assert paths[0].exists()
    assert paths[1].exists()

    assert paths[0].parent.name == "year=2023"
    assert paths[1].parent.name == "year=2024"

    for path in paths:
        dataframe = pl.read_parquet(path)
        assert dataframe.schema == SILVER_SCHEMAS["weather_daily"]


def test_write_dataset_uses_snappy_compression(tmp_path):
    writer = SilverWriter(tmp_path / "silver")

    result = build_weather_result(
        [build_weather_row(date(2025, 1, 1), 28.0)]
    )

    path = writer.write_dataset(result)[0]
    metadata = pq.read_metadata(path)

    assert metadata.row_group(0).column(0).compression == "SNAPPY"


def test_write_dataset_upserts_existing_natural_key(tmp_path):
    writer = SilverWriter(tmp_path / "silver")

    original = build_weather_result(
        [
            build_weather_row(date(2025, 1, 1), 28.0),
            build_weather_row(date(2025, 1, 2), 29.0),
        ]
    )
    writer.write_dataset(original)

    incoming = build_weather_result(
        [
            build_weather_row(date(2025, 1, 1), 31.0),
            build_weather_row(date(2025, 1, 3), 30.0),
        ]
    )
    paths = writer.write_dataset(incoming)

    dataframe = pl.read_parquet(paths[0])

    assert dataframe.height == 3
    assert dataframe.filter(
        pl.col("observation_date") == date(2025, 1, 1)
    )["temperature_2m_mean"].item() == 31.0


def test_write_dataset_is_idempotent(tmp_path):
    writer = SilverWriter(tmp_path / "silver")

    result = build_weather_result(
        [
            build_weather_row(date(2025, 1, 1), 28.0),
            build_weather_row(date(2025, 1, 2), 29.0),
        ]
    )

    writer.write_dataset(result)
    writer.write_dataset(result)

    path = (
        tmp_path
        / "silver"
        / "weather_daily"
        / "year=2025"
        / "data.parquet"
    )
    dataframe = pl.read_parquet(path)

    assert dataframe.height == 2
    assert dataframe["observation_date"].is_sorted()


def test_write_dataset_rejects_duplicate_incoming_keys(tmp_path):
    writer = SilverWriter(tmp_path / "silver")

    row = build_weather_row(date(2025, 1, 1), 28.0)
    result = build_weather_result([row, row])

    with pytest.raises(
        SilverWriterError,
        match="Duplicate natural keys",
    ):
        writer.write_dataset(result)


def test_write_dataset_rejects_invalid_natural_key(tmp_path):
    writer = SilverWriter(tmp_path / "silver")

    result = build_weather_result(
        [build_weather_row(date(2025, 1, 1), 28.0)]
    )
    invalid_result = SilverDatasetResult(
        dataset_name=result.dataset_name,
        dataframe=result.dataframe,
        natural_key=("location_id",),
    )

    with pytest.raises(
        SilverWriterError,
        match="Invalid natural key",
    ):
        writer.write_dataset(invalid_result)


def test_write_dataset_preserves_existing_file_on_write_failure(
    tmp_path,
    monkeypatch,
):
    writer = SilverWriter(tmp_path / "silver")

    original = build_weather_result(
        [build_weather_row(date(2025, 1, 1), 28.0)]
    )
    path = writer.write_dataset(original)[0]
    original_bytes = path.read_bytes()

    incoming = build_weather_result(
        [build_weather_row(date(2025, 1, 1), 31.0)]
    )

    def fail_write(*args, **kwargs):
        raise OSError("Simulated write failure")

    monkeypatch.setattr(pl.DataFrame, "write_parquet", fail_write)

    with pytest.raises(SilverWriterError):
        writer.write_dataset(incoming)

    assert path.read_bytes() == original_bytes
    assert list(path.parent.glob(".silver-*.tmp")) == []
