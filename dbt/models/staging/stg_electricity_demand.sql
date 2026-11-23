select
    entity,
    entity_code,
    is_aggregate_entity,
    date,
    demand_twh

from {{ source('silver', 'electricity_demand') }}
