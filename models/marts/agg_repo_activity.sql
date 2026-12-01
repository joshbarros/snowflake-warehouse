select
    date_trunc('month', pushed_at) as month,
    count(*) as repos_pushed
from {{ ref('fct_repo_snapshot') }}
where pushed_at is not null
group by 1
order by 1
