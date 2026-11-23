select
    entity,
    entity_code,
    date as month,

    sum(emissions_mtco2) filter (
        where series != 'Net imports'
    ) as total_emissions_mtco2,

    sum(emissions_mtco2) filter (
        where series = 'Net imports'
    ) as net_imports_emissions_mtco2,

    count(*) filter (
        where series != 'Net imports'
    ) as emissions_series_count,

    count(*) filter (
        where series = 'Net imports'
    ) as net_imports_series_count,

    count(*) filter (
        where is_aggregate_series
    ) as aggregate_series_count

from {{ ref('stg_power_sector_emissions') }}

where not is_aggregate_series

group by
    entity,
    entity_code,
    date
