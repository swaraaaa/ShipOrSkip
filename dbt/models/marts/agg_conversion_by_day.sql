-- Daily conversion by group, used to check for novelty effects or drift during the test.

select
    exposed_date,
    experiment_group,
    count(*)                       as users,
    sum(converted)                 as conversions,
    avg(cast(converted as {{ dbt.type_float() }})) as conversion_rate
from {{ ref('fct_experiment_users') }}
group by exposed_date, experiment_group
