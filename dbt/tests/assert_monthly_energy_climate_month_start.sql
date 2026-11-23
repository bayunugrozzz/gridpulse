select *
from {{ ref('fct_monthly_energy_climate') }}
where month != date_trunc('month', month)::date
