# GitHub Repository Intelligence Dashboard

An interactive **Power BI** project for analyzing open-source contributor participation, pull request efficiency, issue resolution, backlog health and repository activity.

The project combines community intelligence with repository operational intelligence. It uses a historical GitHub data snapshot and does not maintain a live GitHub connection.

## Dashboard previews

Existing V1 dashboard previews are available in [docs/screenshots](repo-analysis-v2/docs/screenshots):

- [Contributor Insights](repo-analysis-v2/docs/screenshots/Contributor%20Insights.png)
- [Executive Dashboard](repo-analysis-v2/docs/screenshots/Executive%20Dashboard.png)
- [Issue Analysis](repo-analysis-v2/docs/screenshots/Issue%20Analysis.png)
- [Pull Request Analysis](repo-analysis-v2/docs/screenshots/Pull%20Request%20Analysis.png)

## Project objectives

- **Community intelligence:** contributor acquisition, repeat participation, cohorts and 30-day retention.
- **Repository operational intelligence:** issue resolution, pull request outcomes, processing time, open-work aging and historical backlog.

## Key features

- Executive project overview and backlog trend.
- First-observed and active contributor analysis.
- Weekly contributor cohorts and 30-day retention.
- Pull request merged/closed/open outcomes.
- PR processing-time and first-PR merge analysis.
- Issue state, resolution-time and assignment analysis.
- Open-work age buckets and historical backlog.
- Date-grain activity sequences and an all-time commit punch card.
- Independent page slicers and PBIR phone layouts.

## Dashboard pages

The V2 report contains seven pages:

1. **Project pulse** — repository KPIs, activity trends, outcome breakdowns and backlog.
2. **Contributor acquisition and retention** — first-observed contributors, weekly cohorts and retention.
3. **Pull requests: outcomes and speed** — PR outcomes, event trends and merge-duration analysis.
4. **Issue analysis** — issue creation, closure, resolution time and assignment.
5. **Open work and aging** — historical open-work, open-item age and backlog.
6. **Activity sequences** — date-grain contributor sequences and commit punch-card activity.
7. **About this report** — definitions, assumptions, source and limitations.

## Snapshot metrics

These values describe the historical snapshot as of **15 July 2026**, not current repository statistics:

| Metric | Value |
|---|---:|
| Issues | 1,025 |
| Pull requests | 667 |
| Contributors | 260 |
| Aggregate commits | 934 |
| Merged PRs | 574 |
| Closed without merge | 87 |
| Open PRs | 6 |
| Open issues | 44 |

## Tech stack

- Microsoft Power BI Desktop
- Power Query M
- DAX
- PBIP/PBIR
- TMDL
- Python 3.10+
- pandas, jsonschema and requests

## Repository structure

```text
repo-analysis-v2/
├── pbip/
│   ├── GitHubRepositoryIntelligence.pbip
│   ├── GitHubRepositoryIntelligence.Report/
│   └── GitHubRepositoryIntelligence.SemanticModel/
├── data/
├── scripts/
├── tests/
├── reference/
├── docs/
├── v1_original/
├── requirements.txt
└── README.md
```

V1 is preserved as a historical PBIX in `repo-analysis-v2/v1_original/`. The V2 PBIP is the clear report entry point.

## Getting started

From the repository root in Windows PowerShell:

```powershell
Set-Location "repo-analysis-v2"
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\scripts\run_checks.ps1
python scripts/set_data_folder.py
```

Open [repo-analysis-v2/pbip/GitHubRepositoryIntelligence.pbip](repo-analysis-v2/pbip/GitHubRepositoryIntelligence.pbip) in Power BI Desktop, choose **Refresh**, then run [repo-analysis-v2/reference/validation_queries.dax](repo-analysis-v2/reference/validation_queries.dax) in DAX Query View. Compare the results with [repo-analysis-v2/docs/EXPECTED_VALUES.md](repo-analysis-v2/docs/EXPECTED_VALUES.md).

For optional live timestamp extraction, follow [repo-analysis-v2/docs/TIMESTAMP_RECOVERY.md](repo-analysis-v2/docs/TIMESTAMP_RECOVERY.md). It requires a local GitHub token and does not require credentials for the historical snapshot.

## Validation

The repository has:

- 41/41 pipeline vs. V1 snapshot checks passing.
- 9/9 synthetic live timestamp-path checks passing.
- 98 visuals across seven pages with static model-reference and layout checks passing.
- Independent expected values generated from the snapshot CSVs.
- DAX semantics, Desktop refresh and visual interaction requiring manual Power BI Desktop verification.

Static report validation does not claim exact execution or rendering in Power BI Desktop. See [repo-analysis-v2/docs/TESTING.md](repo-analysis-v2/docs/TESTING.md).

## Methodology and limitations

Core methodology and assumptions are documented in [repo-analysis-v2/docs/ARCHITECTURE.md](repo-analysis-v2/docs/ARCHITECTURE.md), [repo-analysis-v2/docs/MEASURES.md](repo-analysis-v2/docs/MEASURES.md) and [repo-analysis-v2/docs/V1_TO_V2_CHANGES.md](repo-analysis-v2/docs/V1_TO_V2_CHANGES.md).

Important limitations include date-only timestamps, first-observed rather than first-ever contributor status, missing review/commenter data, no reopen history and date-grain activity sequence approximation. Full details are in [repo-analysis-v2/docs/LIMITATIONS.md](repo-analysis-v2/docs/LIMITATIONS.md).

## Author

**Anuj C. Kulkarni** (@steam-bell-92)
