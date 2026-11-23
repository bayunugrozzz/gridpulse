select
    entity,
    entity_code,
    is_aggregate_entity,
    date,
    series,
    is_aggregate_series,
    generation_twh,
    share_of_generation_pct

from {{ source('silver', 'electricity_generation') }}
