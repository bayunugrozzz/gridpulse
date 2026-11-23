PIPELINE_RUNS_SCHEMA = """
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id VARCHAR PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    status VARCHAR NOT NULL
        CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED')),
    error_message VARCHAR,
    bronze_object_count INTEGER NOT NULL DEFAULT 0,
    silver_dataset_count INTEGER NOT NULL DEFAULT 0
)
"""

PIPELINE_STATE_SCHEMA = """
CREATE TABLE IF NOT EXISTS pipeline_state (
    state_key VARCHAR PRIMARY KEY,
    watermark_date DATE NOT NULL,
    last_successful_run_id VARCHAR NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
)
"""

METADATA_SCHEMAS = (
    PIPELINE_RUNS_SCHEMA,
    PIPELINE_STATE_SCHEMA,
)
