-- One row per user in the experiment: the table every analysis reads from.

select
    e.user_id,
    e.experiment_group,
    e.landing_page,
    e.exposed_at,
    e.exposed_date,
    e.converted,
    coalesce(c.country, 'Unknown') as country
from {{ ref('int_valid_exposures') }} e
left join {{ ref('stg_countries') }} c
    on e.user_id = c.user_id
