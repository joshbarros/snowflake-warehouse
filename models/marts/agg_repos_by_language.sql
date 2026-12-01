select
    language,
    count(*) as repos,
    round(sum(size_kb) / 1024.0, 1) as total_mb,
    sum(stars) as stars
from {{ ref('fct_repo_snapshot') }}
group by language
order by repos desc
