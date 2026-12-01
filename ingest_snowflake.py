"""Ingest GitHub repo telemetry into Snowflake (PORTFOLIO.ELT.RAW_GITHUB_REPOS).

Key-pair auth. Snapshot-per-run so dbt + Streams/Tasks can build incrementals.
"""
import datetime
import json
import os
import urllib.request

import snowflake.connector
from cryptography.hazmat.primitives import serialization

GH_USER = os.environ.get("GH_USER", "joshbarros")
ACCOUNT = os.environ["SNOWFLAKE_ACCOUNT"]
USER = os.environ.get("SNOWFLAKE_USER", "PORTFOLIO_CLI")
KEY_PATH = os.path.expanduser(os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"])

DDL = [
    "create schema if not exists PORTFOLIO.ELT",
    """
create table if not exists PORTFOLIO.ELT.RAW_GITHUB_REPOS (
    full_name   string,
    name        string,
    language    string,
    size_kb     number,
    stars       number,
    forks       number,
    open_issues number,
    archived    boolean,
    is_fork     boolean,
    pushed_at   timestamp_ntz,
    created_at  timestamp_ntz,
    fetched_at  timestamp_ntz
)
""",
]

INSERT = """
insert into PORTFOLIO.ELT.RAW_GITHUB_REPOS
    (full_name, name, language, size_kb, stars, forks, open_issues,
     archived, is_fork, pushed_at, created_at, fetched_at)
values (%(full_name)s, %(name)s, %(language)s, %(size_kb)s, %(stars)s, %(forks)s,
        %(open_issues)s, %(archived)s, %(is_fork)s, %(pushed_at)s, %(created_at)s, %(fetched_at)s)
"""


def ts(value):
    if not value:
        return None
    return datetime.datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)


def fetch_repos(user):
    repos, page = [], 1
    while page <= 5:
        url = f"https://api.github.com/users/{user}/repos?per_page=100&page={page}&sort=updated"
        req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "snowflake-portfolio"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            batch = json.load(resp)
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return repos


def connect():
    key = open(KEY_PATH, "rb").read()
    p = serialization.load_pem_private_key(key, password=None)
    pk = p.private_bytes(
        serialization.Encoding.DER,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    return snowflake.connector.connect(
        account=ACCOUNT, user=USER, private_key=pk,
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "PORTFOLIO_WH"),
        database="PORTFOLIO", role=os.environ.get("SNOWFLAKE_ROLE", "SYSADMIN"),
    )


def main():
    repos = fetch_repos(GH_USER)
    fetched_at = datetime.datetime.utcnow()
    rows = [
        {
            "full_name": r.get("full_name"), "name": r.get("name"), "language": r.get("language"),
            "size_kb": r.get("size"), "stars": r.get("stargazers_count"), "forks": r.get("forks_count"),
            "open_issues": r.get("open_issues_count"), "archived": r.get("archived"), "is_fork": r.get("fork"),
            "pushed_at": ts(r.get("pushed_at")), "created_at": ts(r.get("created_at")), "fetched_at": fetched_at,
        }
        for r in repos
    ]
    conn = connect()
    try:
        with conn.cursor() as cur:
            for stmt in DDL:
                cur.execute(stmt)
            cur.executemany(INSERT, rows)
            conn.commit()
    finally:
        conn.close()
    print(f"ingested {len(rows)} repos at {fetched_at.isoformat()}")


if __name__ == "__main__":
    main()
