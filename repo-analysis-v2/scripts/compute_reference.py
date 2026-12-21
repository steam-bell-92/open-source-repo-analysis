#!/usr/bin/env python3
"""Compute the EXPECTED value of key DAX measures from the model CSVs (pandas), independent of Power BI.
Writes reference/expected_measures.json, reference/validation_queries.dax (paste into Power BI Desktop > DAX query view)
and docs/EXPECTED_VALUES.md. After opening the PBIP in Desktop, run the DAX query and compare."""
import json, os, sys
import pandas as pd
R = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
src = sys.argv[1] if len(sys.argv) > 1 else "snapshot"
d = lambda n: pd.read_csv(f"{R}/data/model_{src}/{n}.csv", dtype={"userid": str})
I, P, C, A, G, Mt = d("issues"), d("pull_requests"), d("contributors"), d("activity"), d("cohort_grid"), d("meta")
for df, cols in ((I, ["CreatedDate", "ClosedDate"]), (P, ["CreatedDate", "ClosedDate", "MergedDate"]), (A, ["ActivityDate"])):
    for c in cols: df[c] = pd.to_datetime(df[c])
asof = pd.Timestamp(Mt.AsOfDate[0])
merged = int(P.is_merged.sum()); cwm = int((P.Outcome == "Closed without merge").sum()); closedpr = merged + cwm
E = {}  # name -> (value, dax)
def add(name, val, dax=None): E[name] = (None if pd.isna(val) else (round(float(val), 6) if isinstance(val, float) else val), dax or f"[{name}]")
add("Total Issues", len(I)); add("Open Issues", int(I.is_open.sum())); add("Closed Issues", int((~I.is_open).sum()))
add("Has Hour Precision", bool(Mt["HasHourPrecision"].iloc[0]))
add("Issue Closure Rate", (~I.is_open).sum() / len(I)); add("Assigned Issues", int(I.has_assignee.sum())); add("Assignment Rate", I.has_assignee.mean())
add("Avg Issue Resolution Days", I.ResolutionDays.mean()); add("Median Issue Resolution Days", I.ResolutionDays.median())
add("P90 Issue Resolution Days", I.ResolutionDays.quantile(0.9)); add("Same-Day Issue Closure Share", (I.ResolutionDays == 0).sum() / (~I.is_open).sum())
add("Avg Issue Resolution Hours", I.ResolutionHours.mean()); add("Median Issue Resolution Hours", I.ResolutionHours.median())
add("Total PRs", len(P)); add("Open PRs", int(P.is_open.sum())); add("Merged PRs", merged); add("Closed Without Merge", cwm); add("Closed PRs", closedpr)
add("Merge Rate", merged / closedpr); add("Merge Failure Rate", cwm / closedpr)
add("Avg PR Days to Merge", P.DaysToMerge.mean()); add("Median PR Days to Merge", P.DaysToMerge.median()); add("P90 PR Days to Merge", P.DaysToMerge.quantile(0.9))
add("Avg PR Hours to Merge", P.HoursToMerge.mean()); add("Median PR Hours to Merge", P.HoursToMerge.median())
add("Same-Day Merge Share", ((P.is_merged) & (P.DaysToMerge == 0)).sum() / merged)
fp = P[P.IsAuthorsFirstPR & ~P.is_open]; add("First PR Merge Rate", fp.is_merged.mean())
add("All-Time Contributors", len(C)); add("Active Contributors", A.userid.nunique()); add("New Contributors", A[A.IsFirstDay].userid.nunique())
add("Returning Contributors", A.userid.nunique() - A[A.IsFirstDay].userid.nunique()); add("Repeat Contributors", int((C.ActiveDays > 1).sum()))
add("Repeat Contributor Share", (C.ActiveDays > 1).mean())
el = C[C.Eligible30]; add("Eligible 30d", len(el)); add("Retained 30d", int(el.Retained30.sum())); add("30-Day Retention Rate", el.Retained30.mean()); add("Awaiting 30d Window", len(C) - len(el))
add("Contributors With Merged PR", int((C.PRsMerged > 0).sum())); add("PR Authors", int((C.PRsOpened > 0).sum()))
add("Median Days to First Merge", C.DaysFirstObservedToFirstMerge.median()); add("Avg Days to First Merge", C.DaysFirstObservedToFirstMerge.mean())
add("Median Hours First PR to Merge", C.FirstMergedPRHours.median())
add("Contributors With 3+ Day Sequence", int((C.LongestSeqActiveDays >= 3).sum())); add("Avg Longest Sequence Days", C.LongestSeqActiveDays.mean())
add("Longest Sequence Span Days", int(C.LongestSeqSpanDays.max()))
add("Avg Open Issue Age Days", I.AgeDaysAtAsOf.mean()); add("Oldest Open Issue Age Days", int(I.AgeDaysAtAsOf.max()))
add("Open Issues Older Than 30 Days", int((I.AgeDaysAtAsOf > 30).sum())); add("Open PRs Older Than 30 Days", int((P.AgeDaysAtAsOf > 30).sum()))
ok = G[G.IsObserved]; add("Cohort Retention (all observed cells)", ok.ActiveContributors.sum() / ok.CohortSize.sum(), "[Cohort Retention]")
# period slice: week of 2026-05-11 .. 2026-05-17 (DimDate filtered to that range)
a, b = pd.Timestamp("2026-05-11"), pd.Timestamp("2026-05-17"); inr = lambda s: (s >= a) & (s <= b)
S = {}
S["Total Issues"] = int(inr(I.CreatedDate).sum()); S["Total PRs"] = int(inr(P.CreatedDate).sum())
S["Issues Closed in Period"] = int((inr(I.ClosedDate) & ~I.is_open).sum()); S["PRs Merged in Period"] = int((inr(P.MergedDate) & P.is_merged).sum())
S["PRs Closed Without Merge in Period"] = int((inr(P.ClosedDate) & (P.Outcome == "Closed without merge")).sum())
S["Active Contributors"] = int(A[inr(A.ActivityDate)].userid.nunique()); S["New Contributors"] = int(A[inr(A.ActivityDate) & A.IsFirstDay].userid.nunique())
S["Open Issues at Period End"] = int(((I.CreatedDate <= b) & ~(I.ClosedDate.notna() & (I.ClosedDate <= b))).sum())
S["Open PRs at Period End"] = int(((P.CreatedDate <= b) & ~(P.ClosedDate.notna() & (P.ClosedDate <= b))).sum())
S["Contributors Observed to Date"] = int(A[A.ActivityDate <= b].userid.nunique())
S["Work Items Opened"] = S["Total Issues"] + S["Total PRs"]
S["Work Items Closed"] = S["Issues Closed in Period"] + S["PRs Merged in Period"] + S["PRs Closed Without Merge in Period"]
S["Open Work at Period End"] = S["Open Issues at Period End"] + S["Open PRs at Period End"]
json.dump({"source": src, "as_of": str(asof.date()), "all_time": {k: v[0] for k, v in E.items()}, "week_2026-05-11_to_2026-05-17": S}, open(f"{R}/reference/expected_measures.json", "w"), indent=2)
# DAX query for Desktop
rows = [f'    "{k}", {v[1]}' for k, v in E.items()]
q = "// Paste into Power BI Desktop > DAX query view (no slicers applied). Compare with reference/expected_measures.json\nEVALUATE\nROW(\n" + ",\n".join(rows) + "\n)\n\n"
q += "// Period slice: 11-17 May 2026\nEVALUATE\nCALCULATETABLE(\n  ROW(\n" + ",\n".join(f'    "{k}", [{k}]' for k in S) + "\n  ),\n  DimDate[Date] >= DATE(2026,5,11), DimDate[Date] <= DATE(2026,5,17)\n)\n"
open(f"{R}/reference/validation_queries.dax", "w").write(q)
md = ["# Expected measure values", "", f"Computed with pandas from `data/model_{src}` (as-of {asof.date()}), independent of Power BI. After opening the PBIP and refreshing, run `reference/validation_queries.dax` in DAX query view and compare. **These are reference values; the DAX itself has not been executed** (no Power BI engine in the build environment).", "",
      "## All-time (no filters)", "", "| Measure | Expected |", "|---|---|"]
md += [f"| {k} | {'blank' if v[0] is None else v[0]} |" for k, v in E.items()]
md += ["", "## Period slice 11-17 May 2026 (DimDate filtered)", "", "| Measure | Expected |", "|---|---|"] + [f"| {k} | {v} |" for k, v in S.items()]
open(f"{R}/docs/EXPECTED_VALUES.md", "w").write("\n".join(md) + "\n")
print(json.dumps({k: v[0] for k, v in E.items()}, indent=0)[:1800]); print(S)
