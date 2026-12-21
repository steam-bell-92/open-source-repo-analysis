# Timestamp recovery (hour-level data)
V1 stored dates only, so real timestamps must come from GitHub again. `scripts/extract_github.py` does this (stdlib only, no dependencies).
**Status:** implemented and failure-path tested. A full live run was **not possible here**: the shared sandbox IP had exhausted GitHub's 60 requests/hour unauthenticated limit (the script stopped safely and wrote nothing). No credential was requested or used.
## What you need to do (one manual step)
1. Create a **fine-grained personal access token** at GitHub > Settings > Developer settings > Personal access tokens. Repository access: *public repositories (read-only)* is enough; no permissions required for public data.
2. Store it in an environment variable, never in a file or in chat:
   * Windows PowerShell (current session): `$env:GITHUB_TOKEN = Read-Host -AsSecureString ...` or simply `$env:GITHUB_TOKEN="<token>"` typed locally.
   * Persistent: Windows "Edit environment variables" dialog, or a credential manager. Do not commit it.
3. Run `python scripts/extract_github.py` (about 25 requests: issues, pulls, commits). Add `--pr-details` for reviewer-level fields (one request per PR, about 670).
4. Run `python scripts/build_dataset.py --source live`, then `python scripts/set_data_folder.py --live` and refresh in Power BI.
## Safety properties
Token read from environment only; never printed or written; output files replaced atomically only after a complete run; partial runs (`--max-pages`) are refused by the pipeline; rate-limit exhaustion stops with a clear message.
## What changes when real timestamps load
`Meta[TimestampPrecision] = Second`; hour measures (`Avg/Median Issue Resolution Hours`, `Avg/Median PR Hours to Merge`, `Median Hours First PR to Merge`) populate; `user_type` enables real bot flagging; `commits.csv` produces a live punch card. The 72-hour streak rule would then become computable at timestamp precision, but it is **not implemented yet**: the V2 sequence logic stays date-grain and labelled approximate (a future change once real timestamps exist).
