# Operations log (environment, commands, dependencies, files)
**Environment:** Ubuntu 24.04 x86_64, Python 3.12, Node 22, Git 2.43; no Power BI Desktop, .NET or PowerShell. Network allow-list included GitHub (api and raw), PyPI, npm.
**Dependencies installed (project-local venvs only, nothing global):** `pbixray 0.15.6` (+ apsw, kaitaistruct, pandas) in a scratch audit venv; `pandas`, `jsonschema`, `requests` in `repo-analysis-v2/.venv`.
**Secrets:** none used. No GitHub credential was requested or configured. Environment variable names were inspected; no values.
**Original PBIX:** copied to `v1_original/` (read-only); SHA-256 prefix `09e9e25c` matches the uploaded file before and after all work.
**External calls:** GitHub API rate-limit and repo-metadata endpoints (unauthenticated, 3 calls); raw.githubusercontent.com for Microsoft JSON schemas.
**Files created:** everything under `repo-analysis-v2/` (scripts/, tests/, docs/, reference/, data/, pbip/, README.md, CHANGELOG.md, .gitignore). Scratch audit copy in `/tmp/audit` (not part of the project).
**Commands of record:** `scripts/run_checks.sh` (rebuild + all tests), `scripts/fetch_schemas.py`, `scripts/gen_docs.py`.
**Git:** local repository only; no remote configured; nothing pushed.
**Known limitations:** docs/LIMITATIONS.md.
