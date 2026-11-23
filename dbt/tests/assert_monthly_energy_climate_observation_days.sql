select *
from {{ ref('fct_monthly_energy_climate') }}
where observation_days < 1
   or observation_days > day(
       last_day(month)
   )
