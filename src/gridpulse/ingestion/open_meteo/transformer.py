import polars as pl

from gridpulse.ingestion.open_meteo.models import WeatherIngestionResult


def transform_weather_response(
    result: WeatherIngestionResult,
) -> pl.DataFrame:
    location = result.location
    response = result.response
    daily = response.daily

    row_count = len(daily.time)

    return pl.DataFrame(
        {
            "location_id": [location.location_id] * row_count,
            "city": [location.city] * row_count,
            "country": [location.country] * row_count,
            "entity_code": [location.entity_code] * row_count,
            "timezone": [location.timezone] * row_count,
            "requested_latitude": [location.requested_latitude] * row_count,
            "requested_longitude": [location.requested_longitude] * row_count,
            "latitude": [response.latitude] * row_count,
            "longitude": [response.longitude] * row_count,
            "elevation": [response.elevation] * row_count,
            "observation_date": daily.time,
            "temperature_2m_mean": daily.temperature_2m_mean,
            "temperature_2m_max": daily.temperature_2m_max,
            "temperature_2m_min": daily.temperature_2m_min,
            "relative_humidity_2m_mean": daily.relative_humidity_2m_mean,
            "precipitation_sum": daily.precipitation_sum,
            "wind_speed_10m_max": daily.wind_speed_10m_max,
            "shortwave_radiation_sum": daily.shortwave_radiation_sum,
            "weather_code": daily.weather_code,
        }
    )
