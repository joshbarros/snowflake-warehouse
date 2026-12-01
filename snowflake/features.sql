-- Snowflake-native patterns: Streams + Tasks (incremental CDC), Clone, Time Travel, Secure View.
-- Run with a role that owns these objects (SYSADMIN here). Task is resumed for the demo then suspended.

-- 1) Incremental target that only stores the latest snapshot per repo
create or replace table PORTFOLIO.ELT.SNAPSHOT (
    full_name string, stars number, forks number, language string, fetched_at timestamp_ntz
);

-- 2) Stream captures inserts into the raw table
create or replace stream PORTFOLIO.ELT.RAW_STREAM on table PORTFOLIO.ELT.RAW_GITHUB_REPOS;

-- 3) Task merges new rows from the stream into SNAPSHOT (runs only when the stream has data)
create or replace task PORTFOLIO.ELT.MERGE_SNAPSHOT
    warehouse = PORTFOLIO_WH
    schedule = '1 minute'
    when system$stream_has_data('PORTFOLIO.ELT.RAW_STREAM')
as
    merge into PORTFOLIO.ELT.SNAPSHOT t
    using (
        select full_name, stars, forks, language, fetched_at
        from PORTFOLIO.ELT.RAW_STREAM
        where metadata$action = 'INSERT'
    ) s
    on t.full_name = s.full_name
    when matched then update set
        t.stars = s.stars, t.forks = s.forks, t.language = s.language, t.fetched_at = s.fetched_at
    when not matched then insert (full_name, stars, forks, language, fetched_at)
        values (s.full_name, s.stars, s.forks, s.language, s.fetched_at);

alter task PORTFOLIO.ELT.MERGE_SNAPSHOT resume;

-- 4) Zero-copy clone (instant, no storage copy)
create or replace table PORTFOLIO.ELT.SNAPSHOT_CLONE clone PORTFOLIO.ELT.SNAPSHOT;

-- 5) Time Travel: query the table as of an offset ago (syntax kept for reference)
-- select * from PORTFOLIO.ELT.SNAPSHOT at(offset => -60);

-- 6) Secure view hides the full_name column detail from consumers
create or replace secure view PORTFOLIO.ELT.V_REPO_PUBLIC as
    select name, language, size_mb, stars, days_since_push
    from PORTFOLIO.ELT.FCT_REPO_SNAPSHOT;

-- 7) Suspend the task after the demo to avoid warehouse usage
alter task PORTFOLIO.ELT.MERGE_SNAPSHOT suspend;
