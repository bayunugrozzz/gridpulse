select
    location_id,
    city,
    country,
    entity_code,
    timezone,
    requested_latitude,
    requested_longitude,
    latitude,
    longitude,
    elevation,

    observation_date,

    temperature_2m_mean,
    temperature_2m_max,
    temperature_2m_min,
    relative_humidity_2m_mean,
    precipitation_sum,
    wind_speed_10m_max,
    shortwave_radiation_sum,
    weather_code

from {{ source('silver', 'weather_daily') }}
