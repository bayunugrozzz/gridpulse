import polars as pl

SILVER_SCHEMAS: dict[str, pl.Schema] = {
    "weather_daily": pl.Schema(
        {
            "location_id": pl.String,
            "city": pl.String,
            "country": pl.String,
            "entity_code": pl.String,
            "timezone": pl.String,
            "requested_latitude": pl.Float64,
            "requested_longitude": pl.Float64,
            "latitude": pl.Float64,
            "longitude": pl.Float64,
            "elevation": pl.Float64,
            "observation_date": pl.Date,
            "temperature_2m_mean": pl.Float64,
            "temperature_2m_max": pl.Float64,
            "temperature_2m_min": pl.Float64,
            "relative_humidity_2m_mean": pl.Float64,
            "precipitation_sum": pl.Float64,
            "wind_speed_10m_max": pl.Float64,
            "shortwave_radiation_sum": pl.Float64,
            "weather_code": pl.Int64,
        }
    ),
    "electricity_generation": pl.Schema(
        {
            "entity": pl.String,
            "entity_code": pl.String,
            "is_aggregate_entity": pl.Boolean,
            "date": pl.Date,
            "series": pl.String,
            "is_aggregate_series": pl.Boolean,
            "generation_twh": pl.Float64,
            "share_of_generation_pct": pl.Float64,
        }
    ),
    "power_sector_emissions": pl.Schema(
        {
            "entity": pl.String,
            "entity_code": pl.String,
            "is_aggregate_entity": pl.Boolean,
            "date": pl.Date,
            "series": pl.String,
            "is_aggregate_series": pl.Boolean,
            "emissions_mtco2": pl.Float64,
            "share_of_emissions_pct": pl.Float64,
        }
    ),
    "carbon_intensity": pl.Schema(
        {
            "entity": pl.String,
            "entity_code": pl.String,
            "is_aggregate_entity": pl.Boolean,
            "date": pl.Date,
            "emissions_intensity_gco2_per_kwh": pl.Float64,
        }
    ),
    "electricity_demand": pl.Schema(
        {
            "entity": pl.String,
            "entity_code": pl.String,
            "is_aggregate_entity": pl.Boolean,
            "date": pl.Date,
            "demand_twh": pl.Float64,
        }
    ),
}


NATURAL_KEYS: dict[str, tuple[str, ...]] = {
    "weather_daily": ("location_id", "observation_date"),
    "electricity_generation": ("entity_code", "date", "series"),
    "power_sector_emissions": ("entity_code", "date", "series"),
    "carbon_intensity": ("entity_code", "date"),
    "electricity_demand": ("entity_code", "date"),
}
