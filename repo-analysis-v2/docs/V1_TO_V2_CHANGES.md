# V1 to V2: defects found in the Stage 1 audit and how V2 addresses them
| # | V1 finding | V2 change | Status |
|---|---|---|---|
| 1 | Timestamps truncated to date (`type date`) | Pipeline keeps second precision when the source has it; precision flag + blank hour measures when it does not; extractor recovers real timestamps | Pipeline tested; real data needs your token |
| 2 | Pull Requests: model had Created/Closed_date columns the stored M removed | Columns are defined explicitly by the pipeline and model; no dependence on connector column removal | Fixed by construction. V1's original provenance remains unverifiable |
| 3 | DimDate ended before the last PR; text Month/Day with no sort; auto date/time on | DimDate spans through the as-of date, numeric sort columns, marked as date table, auto date/time disabled | Done (static) |
| 4 | Only Created_date related to DimDate: "closed/merged over time" plotted on created date | Inactive Closed/Merged relationships + USERELATIONSHIP measures (`Issues Closed in Period`, `PRs Merged in Period`...) | Done (static) |
| 5 | `Total Contributors` ignored all slicers | `Active Contributors` (period-aware, from Activity) and `All-Time Contributors` (explicitly all-time) | Done |
| 6 | `Merge Rate` divided by all PRs incl. open | merged / decided PRs; `Merge Failure Rate` likewise | Done |
| 7 | `Average PR Processing Time` = created to closed incl. unmerged | `Avg/Median/P90 PR Days to Merge` = created to merged; hour variants gated on precision | Done |
| 8 | Averages on day-truncated data (362 of 981 issues = 0 days) | Median and P90 added; same-day share shown; footer states precision | Done |
| 9 | Display measures returned text | Numeric measures with format strings | Done |
| 10 | `Last Refresh` = NOW() | `As Of Date` from data + `Dataset built (UTC)` in the data note on every page | Done |
| 11 | PR/contributor page state slicers bound to Issues[state] | Period slicer on DimDate (relates to all facts); Outcome/state filtering via donut cross-filtering | Done (static) |
| 12 | Gauge helper measures on punch card table | Gauges replaced by cards; no helper measures needed | Done |
| 13 | Commits KPI presented as filterable | Labelled all-time and not filterable | Done |
| 14 | Hard-coded repo in three queries | Repo is a single extractor argument; model reads CSVs via one `DataFolder` parameter | Done |
| 15 | Assignee column an unexpanded Record | Replaced by `has_assignee` (snapshot) / assignee login (live) | Done |

## Static validation and data-quality audit
| Area | V1/V2 result | Status |
|---|---|---|
| V1 preservation | V1 PBIX hash remains `09e9e25cf96e91a8c55ae6e912f` (SHA-256 prefix) and was not modified | Confirmed |
| Snapshot reconciliation | V2 snapshot reproduces 1,025 issues, 667 PRs, 260 contributors and 934 punch-card commits | Confirmed by independent 41-check pipeline |
| Raw duplicates/nulls | Issue and PR numbers are unique; issue and PR authors and created dates are populated | Confirmed |
| Item-number gaps | Four issue/PR number slots (`82`, `257`, `897`, `1119`) are absent; the cause is not inferred | Confirmed as missing data |
| PBIR/PBIP | 7 pages and 98 visuals validate; 133 visual field references, 9 relationships and 77 measures pass static checks | Static only |
| Windows setup | Added a PowerShell runner and corrected Windows schema lookup and DataFolder setup | Fixed |

## V1 pages to V2 pages
Executive Dashboard -> **Project pulse**; Issue Analysis -> **Issue analysis**; Pull Requests Analysis -> **Pull requests**; Contributor Insights -> **Contributors** and **Activity sequences**.
New: **Open work and aging**, **About this report**. V1 measure coverage: Total Issues/PRs, Open/Closed Issues, Closure Rate, Assigned/Unassigned/Assignment Rate, Merged/Open/Closed PRs, PRs Closed Without Merge, Merge Failure Rate and average durations all remain (some corrected). `Total Commits` became `Commits`.
