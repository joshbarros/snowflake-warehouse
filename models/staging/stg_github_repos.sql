with source as (
    select * from {{ source('elt', 'raw_github_repos') }}
)

, ranked as (
    select
        *,
        row_number() over (partition by full_name order by fetched_at desc) as rn
    from source
)

select
    full_name,
    name,
    language,
    size_kb,
    stars,
    forks,
    open_issues,
    archived,
    is_fork,
    pushed_at,
    created_at,
    fetched_at
from ranked
where rn = 1
