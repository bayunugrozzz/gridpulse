select
    entity,
    entity_code,
    is_aggregate_entity,
    date,
    emissions_intensity_gco2_per_kwh

from {{ source('silver', 'carbon_intensity') }}
