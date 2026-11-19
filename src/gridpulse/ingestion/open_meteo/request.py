from gridpulse.config.models import (
    LocationConfig,
    OpenMeteoConfig,
    ProjectConfig,
)


def build_request_params(
    source_config: OpenMeteoConfig,
    project_config: ProjectConfig,
    location: LocationConfig,
) -> dict[str, str | float]:
    return {
        "latitude": location.latitude,
        "longitude": location.longitude,
        "start_date": project_config.analysis.start_date.isoformat(),
        "end_date": project_config.analysis.end_date.isoformat(),
        "daily": ",".join(source_config.daily_variables),
        "timezone": location.timezone,
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
    }
