# Architecture

```
GitHub REST API --(scripts/extract_github.py, GITHUB_TOKEN env var)--> data/live/*.csv  (ISO-8601 UTC timestamps)
V1 PBIX --(read-only export, pbixray)--------------------------------> data/v1_snapshot/*.csv (date precision)
                          |
                 scripts/build_dataset.py  (all non-trivial logic; tested)
                          v
            data/model_snapshot | model_live  (8 CSVs)  --import-->  Power BI model (TMDL)  -->  7-page report (PBIR)
```
## Why the heavy logic is in Python
The build environment has no Power BI engine, so M and DAX cannot be executed here. First-observed dates, cohort grid, retention
eligibility, sequences, first-merge facts and aging buckets are therefore computed in a pipeline that **is** executed and independently tested;
Power Query only types the columns and DAX only aggregates. Trade-off: refresh is "run the pipeline, then refresh Power BI" instead of a direct GitHub connector refresh.

## Model (9 tables)
| Table | Grain | Key columns |
|---|---|---|
| Issues | issue | number, userid, state, is_open, CreatedDate, ClosedDate, ResolutionDays/Hours, AgeDaysAtAsOf, AgeBucket |
| PullRequests | PR | number, userid, Outcome, is_merged, CreatedDate, MergedDate, ClosedDate, DaysToMerge/HoursToMerge, IsAuthorsFirstPR |
| Contributors | author | userid, FirstObservedDate, CohortWeek, Eligible30, Retained30, PRsMerged, DaysFirstObservedToFirstMerge, SequenceCount, LongestSeqActiveDays |
| Activity | author event (issue/PR opened) | userid, ActivityDate, IsFirstDay, CohortWeek, WeeksSinceCohort |
| CohortGrid | cohort week x week offset | CohortSize, ActiveContributors, IsObserved |
| DimDate | day | Date (key, marked as date table), WeekStart, YearMonth (+ numeric sort columns) |
| Meta | 1 row | AsOfDate, DataSource, TimestampPrecision, HasHourPrecision, BuiltAtUtc |
| PunchCard | weekday x hour | NumberOfCommits (no keys; all-time) |
| _Measures | measures only | 77 measures in display folders |

## Relationships (all many-to-one, single direction)
Active: Issues.CreatedDate, PullRequests.CreatedDate, Activity.ActivityDate -> DimDate.Date; Issues/PullRequests/Activity.userid -> Contributors.userid.
Inactive (used with USERELATIONSHIP): Issues.ClosedDate, PullRequests.MergedDate, PullRequests.ClosedDate -> DimDate.Date.
There is deliberately no DimDate-Contributors path, which avoids ambiguous filter paths. Cohort/retention visuals therefore ignore the period slicer.

## Key rules
* **Contributor** = author of an issue or PR. **First observed** = earliest such date. **Cohort** = Monday-based week of first observed.
* **30-day retention**: eligible if first observed is at least 30 days before the as-of date; retained if active on a later date 1-30 days after. Ineligible contributors are excluded, not counted as lost.
* **As-of date** = latest date in the data (snapshot) or max(data, extraction date) (live). Never `NOW()`.
* **Merge rate** = merged / (merged + closed without merge).
* **Aging** = days between created date and as-of date for open items. **Backlog at date d** = created <= d and not closed <= d.
* **Activity sequence (approximation)** = consecutive active dates with gaps of at most 3 calendar days.
* **Precision**: if any source timestamp is date-only, `TimestampPrecision = Day`, all datetime and hour columns are left empty and hour measures return blank. Nothing is ever fabricated.
