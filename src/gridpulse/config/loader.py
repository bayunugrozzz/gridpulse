from pathlib import Path

import yaml
from pydantic import BaseModel, ValidationError

from gridpulse.config.models import (
    LocationsConfig,
    ProjectConfig,
    SourcesConfig,
)


class ConfigurationError(Exception):
    pass


def find_project_root(start_path: Path | None = None) -> Path:
    start = (start_path or Path(__file__)).resolve()

    for candidate in (start, *start.parents):
        if (candidate / "pyproject.toml").is_file():
            return candidate

    raise ConfigurationError(f"Could not locate project root from: {start}")


def resolve_config_path(config_path: str | Path) -> Path:
    path = Path(config_path)

    if not path.is_absolute():
        path = find_project_root() / path

    return path.resolve()


def load_yaml(config_path: str | Path) -> dict:
    path = resolve_config_path(config_path)

    try:
        with path.open(encoding="utf-8") as file:
            content = yaml.safe_load(file)
    except FileNotFoundError as exc:
        raise ConfigurationError(f"Configuration file not found: {path}") from exc
    except OSError as exc:
        raise ConfigurationError(f"Could not read configuration file: {path}") from exc
    except yaml.YAMLError as exc:
        raise ConfigurationError(f"Invalid YAML syntax in: {path}") from exc

    if not isinstance(content, dict):
        raise ConfigurationError(f"Configuration must contain a YAML mapping: {path}")

    return content


def load_config[ModelType: BaseModel](
    config_path: str | Path,
    model_class: type[ModelType],
) -> ModelType:
    content = load_yaml(config_path)

    try:
        return model_class.model_validate(content)
    except ValidationError as exc:
        raise ConfigurationError(
            f"Configuration validation failed for "
            f"{resolve_config_path(config_path)}:\n{exc}"
        ) from exc


def load_project_config(
    config_path: str | Path = "configs/project.yml",
) -> ProjectConfig:
    return load_config(config_path, ProjectConfig)


def load_locations_config(
    config_path: str | Path = "configs/locations.yml",
) -> LocationsConfig:
    return load_config(config_path, LocationsConfig)


def load_sources_config(
    config_path: str | Path = "configs/sources.yml",
) -> SourcesConfig:
    return load_config(config_path, SourcesConfig)
