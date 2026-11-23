select
    entity,
    entity_code,
    date as month,

    sum(generation_twh) filter (
        where series != 'Net imports'
    ) as total_generation_twh,

    sum(generation_twh) filter (
        where series = 'Net imports'
    ) as net_imports_twh,

    count(*) filter (
        where series != 'Net imports'
    ) as generation_series_count,

    count(*) filter (
        where series = 'Net imports'
    ) as net_imports_series_count,

    count(*) filter (
        where is_aggregate_series
    ) as aggregate_series_count

from {{ ref('stg_electricity_generation') }}

where not is_aggregate_series

group by
    entity,
    entity_code,
    date
