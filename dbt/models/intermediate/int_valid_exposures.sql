-- Keep one clean exposure per user:
--   1. drop rows where group and page disagree (we can't tell which experience the user saw)
--   2. if a user still appears more than once, keep their first exposure

with aligned as (
    select *
    from {{ ref('stg_ab_events') }}
    where not is_misassigned
),

ranked as (
    select
        *,
        row_number() over (partition by user_id order by exposed_at) as exposure_rank
    from aligned
)

select
    user_id,
    exposed_at,
    exposed_date,
    experiment_group,
    landing_page,
    converted
from ranked
where exposure_rank = 1
