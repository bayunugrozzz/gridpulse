select
    location_id,
    city,
    country,
    entity_code,
    timezone,
    latitude,
    longitude,
    elevation,

    date_trunc('month', observation_date)::date as month,

    count(*) as observation_days,

    avg(temperature_2m_mean) as avg_temperature_2m_mean,
    max(temperature_2m_max) as max_temperature_2m_max,
    min(temperature_2m_min) as min_temperature_2m_min,

    avg(relative_humidity_2m_mean) as avg_relative_humidity_2m_mean,
    sum(precipitation_sum) as total_precipitation_sum,
    avg(wind_speed_10m_max) as avg_wind_speed_10m_max,
    sum(shortwave_radiation_sum) as total_shortwave_radiation_sum

from {{ ref('stg_weather_daily') }}

group by
    location_id,
    city,
    country,
    entity_code,
    timezone,
    latitude,
    longitude,
    elevation,
    date_trunc('month', observation_date)::date
