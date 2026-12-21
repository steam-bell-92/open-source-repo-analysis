# Expected measure values

Computed with pandas from `data/model_snapshot` (as-of 2026-07-15), independent of Power BI. Earlier successful DAX query execution in Power BI Desktop was user-reported, not independently repeated in this audit. After opening the PBIP and refreshing, run `reference/validation_queries.dax` in DAX query view and compare. These values are the independent reference, not a claim that the current project revision has passed engine validation.

## All-time (no filters)

| Measure | Expected |
|---|---|
| Total Issues | 1025 |
| Open Issues | 44 |
| Closed Issues | 981 |
| Has Hour Precision | False |
| Issue Closure Rate | 0.957073 |
| Assigned Issues | 600 |
| Assignment Rate | 0.585366 |
| Avg Issue Resolution Days | 2.554536 |
| Median Issue Resolution Days | 1.0 |
| P90 Issue Resolution Days | 6.0 |
| Same-Day Issue Closure Share | 0.369011 |
| Avg Issue Resolution Hours | blank |
| Median Issue Resolution Hours | blank |
| Total PRs | 667 |
| Open PRs | 6 |
| Merged PRs | 574 |
| Closed Without Merge | 87 |
| Closed PRs | 661 |
| Merge Rate | 0.868381 |
| Merge Failure Rate | 0.131619 |
| Avg PR Days to Merge | 0.364111 |
| Median PR Days to Merge | 0.0 |
| P90 PR Days to Merge | 1.0 |
| Avg PR Hours to Merge | blank |
| Median PR Hours to Merge | blank |
| Same-Day Merge Share | 0.785714 |
| First PR Merge Rate | 0.868421 |
| All-Time Contributors | 260 |
| Active Contributors | 260 |
| New Contributors | 260 |
| Returning Contributors | 0 |
| Repeat Contributors | 152 |
| Repeat Contributor Share | 0.584615 |
| Eligible 30d | 207 |
| Retained 30d | 123 |
| 30-Day Retention Rate | 0.594203 |
| Awaiting 30d Window | 53 |
| Contributors With Merged PR | 171 |
| PR Authors | 191 |
| Median Days to First Merge | 1.0 |
| Avg Days to First Merge | 2.374269 |
| Median Hours First PR to Merge | blank |
| Contributors With 3+ Day Sequence | 62 |
| Avg Longest Sequence Days | 2.296154 |
| Longest Sequence Span Days | 36 |
| Avg Open Issue Age Days | 16.545455 |
| Oldest Open Issue Age Days | 50 |
| Open Issues Older Than 30 Days | 8 |
| Open PRs Older Than 30 Days | 0 |
| Cohort Retention (all observed cells) | 0.252454 |

## Period slice 11-17 May 2026 (DimDate filtered)

| Measure | Expected |
|---|---|
| Total Issues | 204 |
| Total PRs | 122 |
| Issues Closed in Period | 165 |
| PRs Merged in Period | 111 |
| PRs Closed Without Merge in Period | 7 |
| Active Contributors | 113 |
| New Contributors | 109 |
| Open Issues at Period End | 42 |
| Open PRs at Period End | 5 |
| Contributors Observed to Date | 113 |
| Work Items Opened | 326 |
| Work Items Closed | 283 |
| Open Work at Period End | 47 |
