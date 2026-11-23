from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class PipelineRun:
    run_id: str
    started_at: datetime
    status: str
    completed_at: datetime | None = None
    error_message: str | None = None
    bronze_object_count: int = 0
    silver_dataset_count: int = 0


@dataclass(frozen=True)
class PipelineState:
    state_key: str
    watermark_date: date
    last_successful_run_id: str
    updated_at: datetime
