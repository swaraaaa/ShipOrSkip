select
    user_id,
    country
from {{ source('raw', 'countries') }}
