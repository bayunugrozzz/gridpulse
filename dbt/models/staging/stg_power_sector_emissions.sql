select
    entity,
    entity_code,
    is_aggregate_entity,
    date,
    series,
    is_aggregate_series,
    emissions_mtco2,
    share_of_emissions_pct

from {{ source('silver', 'power_sector_emissions') }}
