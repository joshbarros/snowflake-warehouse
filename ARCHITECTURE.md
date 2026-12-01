# Architecture

```mermaid
flowchart LR
    API[GitHub API<br/>/users/:user/repos] --> ING[Python ingest<br/>key-pair auth]
    ING --> RAW[(Snowflake · PORTFOLIO.ELT.RAW_GITHUB_REPOS)]
    RAW --> STG[dbt: stg_github_repos]
    STG --> FCT[fct_repo_snapshot]
    STG --> LANG[agg_repos_by_language]
    STG --> ACT[agg_repo_activity]
    RAW --> STREAM[[RAW_STREAM]]
    STREAM --> TASK{TASK: MERGE_SNAPSHOT}
    TASK --> SNAP[(SNAPSHOT)]
    SNAP --> CLONE[(SNAPSHOT_CLONE · zero-copy)]
    FCT --> VIEW[[V_REPO_PUBLIC · secure view]]
    FCT --> BI[BI / consumers]
    LANG --> BI
    ACT --> BI
```

## Layers
- **Ingestion**: `ingest_snowflake.py` pulls the GitHub API and appends a snapshot row per repo,
  idempotent by `(full_name, fetched_at)`.
- **Warehouse (RAW)**: `PORTFOLIO.ELT.RAW_GITHUB_REPOS`, append-only.
- **dbt**: `stg_github_repos` (latest per repo) → marts `fct_repo_snapshot`,
  `agg_repos_by_language`, `agg_repo_activity`, with `unique`/`not_null` tests.
- **Streams/Tasks**: a Stream on RAW feeds a Task (`MERGE_SNAPSHOT`) that maintains an incremental
  `SNAPSHOT` (runs only when `system$stream_has_data`).
- **Security**: key-pair auth; a `SECURE VIEW` (`V_REPO_PUBLIC`) exposes a curated projection.

## Snowflake semantics used

```mermaid
sequenceDiagram
    participant P as ingest
    participant R as RAW_GITHUB_REPOS
    participant S as RAW_STREAM
    participant T as MERGE_SNAPSHOT (task)
    participant N as SNAPSHOT
    P->>R: INSERT snapshot rows
    R-->>S: change data captured
    S->>T: when system$stream_has_data
    T->>N: MERGE (upsert per full_name)
    Note over N: Clone = instant zero-copy<br/>Time Travel = query past offsets
```

## Cost model
- XSMALL warehouse, `AUTO_SUSPEND=60`, `AUTO_RESUME=TRUE`
- Task runs only when the stream has data and is **suspended** outside demos
- No long-lived compute; ingestion is safe to re-run

## CI
Every push runs `dbt parse` (compiles all models + tests, no Snowflake connection needed) in
GitHub Actions — catches Jinja/SQL breakage before it reaches the warehouse.
