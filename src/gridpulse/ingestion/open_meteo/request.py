from gridpulse.config.models import (
    LocationConfig,
    OpenMeteoConfig,
    ProjectConfig,
)
from gridpulse.pipeline.date_range import DateRange


def build_request_params(
    source_config: OpenMeteoConfig,
    project_config: ProjectConfig,
    location: LocationConfig,
    date_range: DateRange | None = None,
) -> dict[str, str | float]:
    start_date = (
        date_range.start_date
        if date_range is not None
        else project_config.analysis.start_date
    )
    end_date = (
        date_range.end_date
        if date_range is not None
        else project_config.analysis.end_date
    )

    return {
        "latitude": location.latitude,
        "longitude": location.longitude,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "daily": ",".join(source_config.daily_variables),
        "timezone": location.timezone,
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
    }
