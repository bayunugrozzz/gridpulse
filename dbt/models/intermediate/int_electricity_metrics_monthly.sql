select
    ci.entity,
    ci.entity_code,
    ci.date as month,

    ci.emissions_intensity_gco2_per_kwh,
    ed.demand_twh

from {{ ref('stg_carbon_intensity') }} as ci

inner join {{ ref('stg_electricity_demand') }} as ed
    on ci.entity_code = ed.entity_code
    and ci.date = ed.date
