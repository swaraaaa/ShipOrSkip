-- Conversion by country and group, used to check whether the effect differs by segment.

select
    country,
    experiment_group,
    count(*)                       as users,
    sum(converted)                 as conversions,
    avg(cast(converted as {{ dbt.type_float() }})) as conversion_rate
from {{ ref('fct_experiment_users') }}
group by country, experiment_group
