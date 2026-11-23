select
    w.entity_code,
    w.country,
    w.location_id,
    w.city,
    w.timezone,
    w.month,

    w.latitude,
    w.longitude,
    w.elevation,

    w.observation_days,
    w.avg_temperature_2m_mean,
    w.max_temperature_2m_max,
    w.min_temperature_2m_min,
    w.avg_relative_humidity_2m_mean,
    w.total_precipitation_sum,
    w.avg_wind_speed_10m_max,
    w.total_shortwave_radiation_sum,

    g.total_generation_twh,
    g.net_imports_twh,
    g.generation_series_count,

    e.total_emissions_mtco2,
    e.net_imports_emissions_mtco2,
    e.emissions_series_count,

    m.emissions_intensity_gco2_per_kwh,
    m.demand_twh

from {{ ref('int_weather_monthly') }} as w

inner join {{ ref('int_electricity_generation_monthly') }} as g
    on w.entity_code = g.entity_code
    and w.month = g.month

inner join {{ ref('int_power_sector_emissions_monthly') }} as e
    on w.entity_code = e.entity_code
    and w.month = e.month

inner join {{ ref('int_electricity_metrics_monthly') }} as m
    on w.entity_code = m.entity_code
    and w.month = m.month
