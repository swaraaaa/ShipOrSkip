-- Fails if any row in the final table shows a user a page that doesn't match their group.
select *
from {{ ref('fct_experiment_users') }}
where (experiment_group = 'control'   and landing_page <> 'old_page')
   or (experiment_group = 'treatment' and landing_page <> 'new_page')
