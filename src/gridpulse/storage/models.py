from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class StoredObject:
    bucket: str
    object_key: str
    etag: str
    size_bytes: int
    content_type: str
    run_id: str
    ingested_at: datetime
