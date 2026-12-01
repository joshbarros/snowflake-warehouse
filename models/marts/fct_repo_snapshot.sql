select
    full_name,
    name,
    coalesce(language, 'Unknown') as language,
    size_kb,
    round(size_kb / 1024.0, 1) as size_mb,
    stars,
    forks,
    open_issues,
    archived,
    is_fork,
    pushed_at,
    created_at,
    datediff('day', pushed_at, current_timestamp()) as days_since_push
from {{ ref('stg_github_repos') }}
