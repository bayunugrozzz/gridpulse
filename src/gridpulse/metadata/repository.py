from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime

import duckdb

from gridpulse.metadata.models import PipelineRun, PipelineState
from gridpulse.metadata.storage import MetadataStorage


class MetadataRepositoryError(Exception):
    pass


class MetadataRepository:
    def __init__(
        self,
        storage: MetadataStorage | None = None,
    ) -> None:
        self.storage = storage or MetadataStorage()
        self.storage.initialize()

    @contextmanager
    def _transaction(
        self,
    ) -> Iterator[duckdb.DuckDBPyConnection]:
        with self.storage.connection() as connection:
            connection.execute("BEGIN TRANSACTION")

            try:
                yield connection
                connection.execute("COMMIT")
            except Exception:
                try:
                    connection.execute("ROLLBACK")
                except duckdb.Error:
                    pass
                raise

    def start_run(
        self,
        run_id: str,
        started_at: datetime,
    ) -> None:
        self._validate_run_id(run_id)
        self._validate_timestamp(started_at)

        try:
            with self._transaction() as connection:
                connection.execute(
                    """
                    INSERT INTO pipeline_runs (
                        run_id,
                        started_at,
                        status
                    )
                    VALUES (?, ?, 'RUNNING')
                    """,
                    [run_id, started_at],
                )
        except duckdb.Error as exc:
            raise MetadataRepositoryError(
                f"Unable to create pipeline run '{run_id}'"
            ) from exc

    def mark_failed(
        self,
        run_id: str,
        completed_at: datetime,
        error_message: str,
    ) -> None:
        self._validate_run_id(run_id)
        self._validate_timestamp(completed_at)

        if not error_message.strip():
            raise MetadataRepositoryError(
                "Error message must not be empty"
            )

        try:
            with self._transaction() as connection:
                self._require_running(connection, run_id)

                connection.execute(
                    """
                    UPDATE pipeline_runs
                    SET
                        completed_at = ?,
                        status = 'FAILED',
                        error_message = ?
                    WHERE run_id = ?
                    """,
                    [completed_at, error_message, run_id],
                )
        except duckdb.Error as exc:
            raise MetadataRepositoryError(
                f"Unable to mark pipeline run '{run_id}' as failed"
            ) from exc

    def complete_success(
        self,
        run_id: str,
        completed_at: datetime,
        bronze_object_count: int,
        silver_dataset_count: int,
        watermarks: dict[str, date],
    ) -> None:
        self._validate_run_id(run_id)
        self._validate_timestamp(completed_at)

        if bronze_object_count < 0 or silver_dataset_count < 0:
            raise MetadataRepositoryError(
                "Pipeline counts must not be negative"
            )

        if not watermarks:
            raise MetadataRepositoryError(
                "Watermarks cannot be empty"
            )

        for state_key, watermark_date in watermarks.items():
            if not state_key.strip():
                raise MetadataRepositoryError(
                    "State key must not be empty"
                )

            if not isinstance(watermark_date, date) or isinstance(
                watermark_date, datetime
            ):
                raise MetadataRepositoryError(
                    f"Invalid watermark date for '{state_key}'"
                )

        try:
            with self._transaction() as connection:
                self._require_running(connection, run_id)

                connection.execute(
                    """
                    UPDATE pipeline_runs
                    SET
                        completed_at = ?,
                        status = 'SUCCESS',
                        bronze_object_count = ?,
                        silver_dataset_count = ?
                    WHERE run_id = ?
                    """,
                    [
                        completed_at,
                        bronze_object_count,
                        silver_dataset_count,
                        run_id,
                    ],
                )

                for state_key, watermark_date in watermarks.items():
                    connection.execute(
                        """
                        INSERT INTO pipeline_state (
                            state_key,
                            watermark_date,
                            last_successful_run_id,
                            updated_at
                        )
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT (state_key)
                        DO UPDATE SET
                            watermark_date = EXCLUDED.watermark_date,
                            last_successful_run_id =
                                EXCLUDED.last_successful_run_id,
                            updated_at = EXCLUDED.updated_at
                        """,
                        [
                            state_key,
                            watermark_date,
                            run_id,
                            completed_at,
                        ],
                    )
        except duckdb.Error as exc:
            raise MetadataRepositoryError(
                f"Unable to complete pipeline run '{run_id}'"
            ) from exc

    def get_run(self, run_id: str) -> PipelineRun | None:
        self._validate_run_id(run_id)

        try:
            with self.storage.connection() as connection:
                row = connection.execute(
                    """
                    SELECT
                        run_id,
                        started_at,
                        status,
                        completed_at,
                        error_message,
                        bronze_object_count,
                        silver_dataset_count
                    FROM pipeline_runs
                    WHERE run_id = ?
                    """,
                    [run_id],
                ).fetchone()
        except duckdb.Error as exc:
            raise MetadataRepositoryError(
                f"Unable to retrieve pipeline run '{run_id}'"
            ) from exc

        if row is None:
            return None

        return PipelineRun(*row)

    def get_state(self, state_key: str) -> PipelineState | None:
        if not state_key.strip():
            raise MetadataRepositoryError(
                "State key must not be empty"
            )

        try:
            with self.storage.connection() as connection:
                row = connection.execute(
                    """
                    SELECT
                        state_key,
                        watermark_date,
                        last_successful_run_id,
                        updated_at
                    FROM pipeline_state
                    WHERE state_key = ?
                    """,
                    [state_key],
                ).fetchone()
        except duckdb.Error as exc:
            raise MetadataRepositoryError(
                f"Unable to retrieve pipeline state '{state_key}'"
            ) from exc

        if row is None:
            return None

        return PipelineState(*row)

    @staticmethod
    def _require_running(
        connection: duckdb.DuckDBPyConnection,
        run_id: str,
    ) -> None:
        row = connection.execute(
            """
            SELECT status
            FROM pipeline_runs
            WHERE run_id = ?
            """,
            [run_id],
        ).fetchone()

        if row is None:
            raise MetadataRepositoryError(
                f"Pipeline run '{run_id}' does not exist"
            )

        if row[0] != "RUNNING":
            raise MetadataRepositoryError(
                f"Pipeline run '{run_id}' is not RUNNING"
            )

    @staticmethod
    def _validate_run_id(run_id: str) -> None:
        if not run_id or not run_id.strip():
            raise MetadataRepositoryError(
                "Run ID must not be empty"
            )

    @staticmethod
    def _validate_timestamp(value: datetime) -> None:
        if value.tzinfo is None or value.utcoffset() is None:
            raise MetadataRepositoryError(
                "Timestamp must be timezone-aware"
            )
