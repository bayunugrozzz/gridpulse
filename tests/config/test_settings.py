import pytest
from pydantic import ValidationError

from gridpulse.config.settings import Settings, get_settings


def set_required_environment(monkeypatch):
    values = {
        "GRIDPULSE_ENV": "development",
        "GRIDPULSE_LOG_LEVEL": "INFO",
        "MINIO_ENDPOINT": "http://minio:9000",
        "MINIO_ACCESS_KEY": "gridpulse",
        "MINIO_SECRET_KEY": "test-secret",
        "MINIO_BUCKET_BRONZE": "gridpulse-bronze",
        "DUCKDB_PATH": "data/metadata/gridpulse.duckdb",
    }

    for key, value in values.items():
        monkeypatch.setenv(key, value)


def test_settings_loads_environment_variables(monkeypatch):
    set_required_environment(monkeypatch)
    monkeypatch.setenv("EMBER_API_KEY", "test-ember-key")

    settings = Settings(_env_file=None)

    assert settings.environment == "development"
    assert settings.log_level == "INFO"
    assert str(settings.minio_endpoint) == "http://minio:9000/"
    assert settings.minio_access_key == "gridpulse"
    assert settings.minio_bucket_bronze == "gridpulse-bronze"
    assert str(settings.duckdb_path) == "data/metadata/gridpulse.duckdb"
    assert settings.ember_api_key is not None
    assert settings.ember_api_key.get_secret_value() == "test-ember-key"


def test_settings_allows_missing_ember_api_key(monkeypatch):
    set_required_environment(monkeypatch)
    monkeypatch.delenv("EMBER_API_KEY", raising=False)

    settings = Settings(_env_file=None)

    assert settings.ember_api_key is None


def test_settings_masks_secret_values(monkeypatch):
    set_required_environment(monkeypatch)
    monkeypatch.setenv("EMBER_API_KEY", "test-ember-key")

    settings = Settings(_env_file=None)
    representation = repr(settings)

    assert "test-secret" not in representation
    assert "test-ember-key" not in representation


def test_settings_rejects_missing_required_minio_credentials(monkeypatch):
    set_required_environment(monkeypatch)
    monkeypatch.delenv("MINIO_SECRET_KEY")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_rejects_invalid_environment(monkeypatch):
    set_required_environment(monkeypatch)
    monkeypatch.setenv("GRIDPULSE_ENV", "staging")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_get_settings_returns_cached_instance(monkeypatch):
    set_required_environment(monkeypatch)
    get_settings.cache_clear()

    first = get_settings()
    second = get_settings()

    assert first is second

    get_settings.cache_clear()
