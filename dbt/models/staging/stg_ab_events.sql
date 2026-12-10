-- Clean types and flag rows where the assigned group and the page served disagree.

with source as (
    select * from {{ source('raw', 'ab_events') }}
)

select
    user_id,
    cast(timestamp as timestamp)                         as exposed_at,
    cast(cast(timestamp as timestamp) as date)           as exposed_date,
    {{ adapter.quote('group') }}                                              as experiment_group,
    landing_page,
    converted,
    case
        when {{ adapter.quote('group') }} = 'control'   and landing_page = 'old_page' then false
        when {{ adapter.quote('group') }} = 'treatment' and landing_page = 'new_page' then false
        else true
    end                                                  as is_misassigned
from source
