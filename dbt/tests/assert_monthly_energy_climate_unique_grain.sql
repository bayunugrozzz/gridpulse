select
    entity_code,
    location_id,
    month,
    count(*) as row_count
from {{ ref('fct_monthly_energy_climate') }}
group by
    entity_code,
    location_id,
    month
having count(*) > 1
