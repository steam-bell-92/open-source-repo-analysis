# GitHub Repository Intelligence Dashboard V2

Contributor- and flow-focused Power BI report for the GitHub repository `steam-bell-92/python-mini-project`.
V1.0 (`v1_original/open-source-repo-analysis.pbix`, read-only backup, SHA-256 starts `09e9e25c`) is preserved untouched.

## What V2 adds
Contributor acquisition and weekly cohorts, new vs returning contributors, 30-day retention with proper observation windows, first-PR-merge
and merge-outcome analysis, open-work aging and historical backlog, date-grain activity sequences (labelled as approximations), a corrected
date model, corrected measures, and a timestamp-recovery path. See `docs/V1_TO_V2_CHANGES.md`.

## Status (read this first)
| Part | State |
|---|---|
| Data pipeline (`scripts/build_dataset.py`) | **Built and tested** (41 independent checks + live-path test pass) |
| Semantic model (TMDL) and report (PBIR, 7 pages, 98 visuals) | **Statically checked** (field/model references, layout and local schema fallbacks; exact current PBIR schemas unavailable) |
| DAX, M and visuals inside **Power BI Desktop** | Earlier successful opening, refresh, DAX queries and rendering were user-reported. The new state slicers and phone reflow still need Desktop verification. See `docs/TESTING.md` |
| Real timestamps (hour-level) | **Ready but needs your GitHub token run locally**: `docs/TIMESTAMP_RECOVERY.md` |

## Quick start (Windows, recent Power BI Desktop; enable PBIR preview if needed)
1. Python 3.10+ with `pandas` and `jsonschema`, using PowerShell:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install pandas jsonschema
   ```
2. Run `.\scripts\run_checks.ps1` on Windows (or `scripts/run_checks.sh` in a compatible shell) to rebuild the snapshot, run tests and validate the existing PBIP.
3. `python scripts/set_data_folder.py` points the model at `data/model_snapshot` (V1 data, date precision).
4. Open `pbip/GitHubRepositoryIntelligence.pbip` in Power BI Desktop, **Refresh**, then run `reference/validation_queries.dax` in DAX query view and compare with `docs/EXPECTED_VALUES.md`.
5. For hour-level data follow `docs/TIMESTAMP_RECOVERY.md`, then `python scripts/set_data_folder.py --live`.

## Layout
| Path | Purpose |
|---|---|
| `v1_original/` | untouched V1 PBIX (read-only) |
| `data/v1_snapshot/` | tables exported read-only from the V1 PBIX |
| `data/model_snapshot/`, `data/model_live/` | model-ready CSVs produced by the pipeline |
| `scripts/` | extractor, pipeline, project generator, validators, helpers |
| `tests/` | live-path test with a synthetic fixture |
| `pbip/` | generated Power BI project (semantic model + report) |
| `docs/` | architecture, V1-to-V2 changes, measures, limitations, testing, timestamp recovery, operations log |
| `reference/` | expected values, DAX validation queries, downloaded JSON schemas |

`pbip/` is generated, but `scripts/build_pbip.py` deletes and recreates the entire PBIP folder. It does not preserve Desktop-created phone layouts or the current page-specific state slicers. Do not run it against this revision without first preserving those changes and updating the generator; use the existing PBIP for Desktop verification.
