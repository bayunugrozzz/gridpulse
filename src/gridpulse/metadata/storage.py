from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import duckdb

from gridpulse.config import get_settings
from gridpulse.config.loader import resolve_config_path
from gridpulse.metadata.schema import METADATA_SCHEMAS


class MetadataStorageError(Exception):
    pass


class MetadataStorage:
    def __init__(
        self,
        db_path: str | Path | None = None,
    ) -> None:
        configured_path = (
            db_path if db_path is not None else get_settings().duckdb_path
        )
        self.db_path = resolve_config_path(configured_path)

    @contextmanager
    def connection(self) -> Iterator[duckdb.DuckDBPyConnection]:
        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        try:
            connection = duckdb.connect(str(self.db_path))
        except duckdb.Error as exc:
            raise MetadataStorageError(
                "Unable to connect to metadata database"
            ) from exc

        try:
            yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        try:
            with self.connection() as connection:
                for schema in METADATA_SCHEMAS:
                    connection.execute(schema)
        except duckdb.Error as exc:
            raise MetadataStorageError(
                "Unable to initialize metadata database"
            ) from exc
