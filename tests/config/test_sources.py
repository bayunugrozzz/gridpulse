import pytest
from pydantic import ValidationError

from gridpulse.config import (
    EmberConfig,
    OpenMeteoConfig,
    SourcesConfig,
    load_sources_config,
)


def valid_open_meteo(**overrides):
    data = {
        "base_url": "https://archive-api.open-meteo.com/v1/archive",
        "timeout_seconds": 30,
        "max_retries": 3,
        "retry_backoff_seconds": 1.0,
        "daily_variables": [
            "temperature_2m_mean",
            "temperature_2m_max",
            "temperature_2m_min",
            "relative_humidity_2m_mean",
            "precipitation_sum",
            "wind_speed_10m_max",
            "shortwave_radiation_sum",
            "weather_code",
        ],
    }
    data.update(overrides)
    return data


def valid_ember(**overrides):
    data = {
        "base_url": "https://api.ember-energy.org/v1",
        "timeout_seconds": 30,
        "max_retries": 3,
        "retry_backoff_seconds": 1.0,
        "datasets": [
            "electricity-generation",
            "power-sector-emissions",
            "carbon-intensity",
            "electricity-demand",
        ],
    }
    data.update(overrides)
    return data


def test_load_sources_config():
    config = load_sources_config()

    assert isinstance(config, SourcesConfig)
    assert isinstance(config.sources.open_meteo, OpenMeteoConfig)
    assert isinstance(config.sources.ember, EmberConfig)
    assert len(config.sources.open_meteo.daily_variables) == 8
    assert len(config.sources.ember.datasets) == 4


def test_open_meteo_config_accepts_valid_configuration():
    config = OpenMeteoConfig(**valid_open_meteo())

    assert str(config.base_url).startswith("https://")
    assert config.timeout_seconds == 30
    assert config.max_retries == 3


def test_open_meteo_config_rejects_invalid_url():
    with pytest.raises(ValidationError):
        OpenMeteoConfig(**valid_open_meteo(base_url="not-a-url"))


@pytest.mark.parametrize("timeout", [0, -1])
def test_open_meteo_config_rejects_invalid_timeout(timeout):
    with pytest.raises(ValidationError):
        OpenMeteoConfig(**valid_open_meteo(timeout_seconds=timeout))


def test_open_meteo_config_rejects_negative_retries():
    with pytest.raises(ValidationError):
        OpenMeteoConfig(**valid_open_meteo(max_retries=-1))


def test_open_meteo_config_rejects_unsupported_variable():
    with pytest.raises(ValidationError):
        OpenMeteoConfig(
            **valid_open_meteo(daily_variables=["unsupported_weather_variable"])
        )


def test_open_meteo_config_rejects_duplicate_variables():
    with pytest.raises(ValidationError):
        OpenMeteoConfig(
            **valid_open_meteo(
                daily_variables=[
                    "temperature_2m_mean",
                    "temperature_2m_mean",
                ]
            )
        )


def test_ember_config_accepts_valid_configuration():
    config = EmberConfig(**valid_ember())

    assert str(config.base_url).startswith("https://")
    assert len(config.datasets) == 4


def test_ember_config_rejects_invalid_url():
    with pytest.raises(ValidationError):
        EmberConfig(**valid_ember(base_url="not-a-url"))


def test_ember_config_rejects_unsupported_dataset():
    with pytest.raises(ValidationError):
        EmberConfig(**valid_ember(datasets=["unsupported-dataset"]))


def test_ember_config_rejects_duplicate_datasets():
    with pytest.raises(ValidationError):
        EmberConfig(
            **valid_ember(
                datasets=[
                    "electricity-generation",
                    "electricity-generation",
                ]
            )
        )


def test_sources_config_requires_both_sources():
    with pytest.raises(ValidationError):
        SourcesConfig(
            sources={
                "open_meteo": valid_open_meteo(),
            }
        )


def test_sources_config_rejects_unknown_source():
    with pytest.raises(ValidationError):
        SourcesConfig(
            sources={
                "open_meteo": valid_open_meteo(),
                "ember": valid_ember(),
                "unknown_source": {},
            }
        )
