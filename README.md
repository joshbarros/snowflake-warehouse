# snowflake-warehouse

Production-shaped **ELT into Snowflake**: GitHub API → Python ingest → Snowflake `RAW` → **dbt**
(staging + marts, tested) → secure view, with Snowflake-native **Streams + Tasks (CDC)**, zero-copy
**Clone** and **Time Travel**. Key-pair auth, least-privilege role, cost-aware.

## What this proves
- **Key-pair auth** (no passwords) + least-privilege `SYSADMIN` on a dedicated `PORTFOLIO_WH`
- **dbt-snowflake** staging → marts with unique/not_null tests as a merge gate
- **Snowflake-native patterns**: Streams + Tasks (incremental CDC), Clone, Time Travel, Secure View
- **Cost discipline**: XSMALL warehouse, `AUTO_SUSPEND=60`, task suspended after the demo

## Stack
Python · Snowflake · dbt-snowflake · GitHub API · key-pair (RSA) auth

## Run
```bash
export SNOWFLAKE_ACCOUNT=dgzcnjz-slb26036
export SNOWFLAKE_USER=PORTFOLIO_CLI
export SNOWFLAKE_PRIVATE_KEY_PATH=~/.snowflake/rsa_key.p8
pip install -r requirements.txt

python ingest_snowflake.py          # GitHub API -> PORTFOLIO.ELT.RAW_GITHUB_REPOS
dbt run  --profiles-dir .           # stg_github_repos -> fct_repo_snapshot / agg_*
dbt test --profiles-dir .           # 9 data tests gate the build
```

## Evidence (captured from a live run)
| Check | Result |
| --- | --- |
| Ingest | **214 repos** into `PORTFOLIO.ELT.RAW_GITHUB_REPOS` |
| dbt run | **4/4** models built |
| dbt test | **9/9 PASS** |
| Streams (CDC) | `DEMO_STREAM` captured `(1,INSERT),(2,INSERT),(3,INSERT)` |
| Clone | clone frozen at **3** rows while base grew to **4** |
| Time Travel | current `after` vs `AT(offset => -3s)` → `before` |
| Secure view | top repos: `yt-series-terraform-azure` (21★), `kube-news` (2★) |

## Snowflake features
See [`snowflake/features.sql`](snowflake/features.sql):
- **Streams + Tasks**: `RAW_STREAM` → `MERGE_SNAPSHOT` task (runs only when `system$stream_has_data`)
- **Zero-copy Clone**: `SNAPSHOT_CLONE CLONE SNAPSHOT`
- **Time Travel**: `... AT(offset => -60)` / `AT(timestamp => ...)`
- **Secure View**: `V_REPO_PUBLIC` exposes a curated projection without `full_name`
- **dbt marts**: `FCT_REPO_SNAPSHOT`, `AGG_REPOS_BY_LANGUAGE`, `AGG_REPO_ACTIVITY`

## Cost guardrails
- Warehouse `PORTFOLIO_WH`: **XSMALL**, `AUTO_SUSPEND=60`, `AUTO_RESUME=TRUE`
- Task **suspended** after the demonstration (no continuous compute)
- Ingestion is idempotent per `fetched_at`; safe to re-run

## Layout
```
snowflake-warehouse/
├─ ingest_snowflake.py      # GitHub API -> RAW (key-pair auth)
├─ models/
│  ├─ staging/stg_github_repos.sql
│  └─ marts/{fct_repo_snapshot,agg_repos_by_language,agg_repo_activity}.sql
├─ snowflake/features.sql   # Streams/Tasks, Clone, Time Travel, Secure View
├─ profiles.yml             # dbt-snowflake (env-driven, key-pair)
├─ requirements.txt
└─ ARCHITECTURE.md
```
