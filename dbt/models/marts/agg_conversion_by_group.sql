select
    experiment_group,
    count(*)                       as users,
    sum(converted)                 as conversions,
    avg(cast(converted as {{ dbt.type_float() }})) as conversion_rate
from {{ ref('fct_experiment_users') }}
group by experiment_group
