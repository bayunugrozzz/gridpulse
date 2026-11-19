import pytest

from gridpulse.config import (
    ConfigurationError,
    ProjectConfig,
    find_project_root,
    load_config,
    load_locations_config,
    load_project_config,
    load_yaml,
    resolve_config_path,
)


def test_find_project_root():
    root = find_project_root()

    assert (root / "pyproject.toml").is_file()


def test_resolve_relative_config_path():
    path = resolve_config_path("configs/project.yml")

    assert path.is_absolute()
    assert path.is_file()
    assert path.name == "project.yml"


def test_load_yaml_reads_mapping():
    content = load_yaml("configs/project.yml")

    assert isinstance(content, dict)
    assert "project" in content


def test_load_project_config():
    config = load_project_config()

    assert isinstance(config, ProjectConfig)
    assert config.project.name == "gridpulse"
    assert config.analysis.start_date.isoformat() == "2023-01-01"
    assert config.analysis.end_date.isoformat() == "2025-12-31"


def test_load_locations_config():
    config = load_locations_config()

    assert len(config.locations) == 4
    assert {item.entity_code for item in config.locations} == {
        "THA",
        "PHL",
        "AUS",
        "DEU",
    }


def test_load_yaml_rejects_missing_file(tmp_path):
    missing_file = tmp_path / "missing.yml"

    with pytest.raises(ConfigurationError, match="not found"):
        load_yaml(missing_file)


def test_load_yaml_rejects_invalid_yaml(tmp_path):
    invalid_file = tmp_path / "invalid.yml"
    invalid_file.write_text("project: [unclosed", encoding="utf-8")

    with pytest.raises(ConfigurationError, match="Invalid YAML syntax"):
        load_yaml(invalid_file)


def test_load_yaml_rejects_non_mapping_yaml(tmp_path):
    invalid_file = tmp_path / "sequence.yml"
    invalid_file.write_text("- item one\n- item two\n", encoding="utf-8")

    with pytest.raises(ConfigurationError, match="YAML mapping"):
        load_yaml(invalid_file)


def test_load_config_rejects_invalid_model(tmp_path):
    invalid_file = tmp_path / "invalid_project.yml"
    invalid_file.write_text(
        "project:\n  name: gridpulse\n",
        encoding="utf-8",
    )

    with pytest.raises(
        ConfigurationError,
        match="Configuration validation failed",
    ):
        load_config(invalid_file, ProjectConfig)
