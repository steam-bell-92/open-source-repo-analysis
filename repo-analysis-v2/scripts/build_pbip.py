#!/usr/bin/env python3
"""Generate the V2 Power BI project (PBIP: TMDL semantic model + PBIR report) from the specs below.

    python scripts/build_pbip.py            # regenerates pbip/ (idempotent)
Validation: python scripts/validate_pbip.py (JSON schemas, model/report reference checks).
NOTE: generated without Power BI Desktop available - see docs/LIMITATIONS.md.
"""
import csv, json, os, shutil, uuid

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PBIP = os.path.join(ROOT, "pbip")
NAME = "GitHubRepositoryIntelligence"
SM, RP = f"{NAME}.SemanticModel", f"{NAME}.Report"
SNAP = os.path.join(ROOT, "data", "model_snapshot")
NS = uuid.UUID("6f0f2c1e-4b57-4c5e-9d7e-0a1b2c3d4e5f")
gid = lambda *p: str(uuid.uuid5(NS, "/".join(p)))
hid = lambda *p: uuid.uuid5(NS, "/".join(p)).hex[:20]

# ----------------------------------------------------------------------------------------------- columns
DATE = {"CreatedDate", "UpdatedDate", "ClosedDate", "MergedDate", "ActivityDate", "FirstObservedDate", "CohortWeek", "ActivityWeek",
        "LastActiveDate", "FirstPRCreatedDate", "FirstMergedDate", "Date", "WeekStart", "AsOfDate"}
DATETIME = {"created_at", "updated_at", "closed_at", "merged_at", "ActivityAt", "BuiltAtUtc"}
BOOL = {"is_open", "has_assignee", "is_merged", "IsAuthorsFirstPR", "IsFirstDay", "Eligible30", "Retained30", "IsObserved", "HasHourPrecision", "IsAsOfDate"}
INT = {"number", "Number", "comments", "ResolutionDays", "AgeDaysAtAsOf", "AgeBucketSort", "DaysToMerge", "DaysToClose", "WeeksSinceCohort",
       "DaysSinceFirst", "ActiveDays", "IssuesOpened", "PRsOpened", "PRsMerged", "DaysFirstObservedToFirstMerge", "FirstMergedPRDays",
       "SequenceCount", "LongestSeqActiveDays", "LongestSeqSpanDays", "LongestSeqBucketSort", "CohortSize", "ActiveContributors", "Year",
       "MonthNum", "YearMonthSort", "DayOfWeekNum", "DayOfWeek", "HourOfDay", "NumberOfCommits", "RetentionWindowDays", "SequenceGapDays"}
DOUBLE = {"ResolutionHours", "HoursToMerge", "FirstMergedPRHours"}
HIDDEN = {"AgeBucketSort", "LongestSeqBucketSort", "YearMonthSort", "DayOfWeekNum", "DayOfWeek", "RetentionWindowDays", "SequenceGapDays", "HasHourPrecision"}
SORT_BY = {("Issues", "AgeBucket"): "AgeBucketSort", ("PullRequests", "AgeBucket"): "AgeBucketSort",
           ("Contributors", "LongestSeqBucket"): "LongestSeqBucketSort", ("DimDate", "YearMonth"): "YearMonthSort",
           ("DimDate", "MonthName"): "MonthNum", ("DimDate", "DayName"): "DayOfWeekNum", ("PunchCard", "DayName"): "DayOfWeek"}
TABLES = [("Issues", "issues.csv"), ("PullRequests", "pull_requests.csv"), ("Contributors", "contributors.csv"), ("Activity", "activity.csv"),
          ("CohortGrid", "cohort_grid.csv"), ("DimDate", "dim_date.csv"), ("Meta", "meta.csv"), ("PunchCard", "punch_card.csv")]
DESC = {"Issues": "One row per issue (pull requests excluded). Timestamps are date-only when Meta[TimestampPrecision] = Day.",
        "PullRequests": "One row per pull request. Outcome = Merged / Closed without merge / Open.",
        "Contributors": "One row per author of an issue or pull request. First-observed, retention eligibility, sequences and first-merge facts are computed in scripts/build_dataset.py.",
        "Activity": "Author-side events: issue opened, PR opened. Drives new vs returning contributors and weekly cohorts.",
        "CohortGrid": "Weekly cohort x calendar-week offset. IsObserved = the calendar week is fully elapsed at the as-of date.",
        "DimDate": "Calendar from first activity to the data as-of date. Active relationships use created/activity dates; closed/merged dates are inactive (USERELATIONSHIP).",
        "Meta": "Single row: as-of date, data source, timestamp precision, pipeline settings.",
        "PunchCard": "Commits by weekday x hour (7 x 24). No author or date key: not filterable by date or contributor."}


def tcol(name):
    if name in DATE: return "dateTime", "type date", "dd mmm yyyy"
    if name in DATETIME: return "dateTime", "type datetime", "yyyy-mm-dd hh:nn:ss"
    if name in BOOL: return "boolean", "type logical", None
    if name in INT: return "int64", "Int64.Type", "0"
    if name in DOUBLE: return "double", "type number", "0.00"
    return "string", "type text", None


def table_tmdl(tname, fname):
    cols = next(csv.reader(open(os.path.join(SNAP, fname), encoding="utf-8")))
    L = [f"table {tname}", f"\tlineageTag: {gid('table', tname)}"]
    if tname == "DimDate": L.insert(1, "\tdataCategory: Time")
    for c in cols:
        dt, _, fmt = tcol(c)
        L += [f"\tcolumn {c}", f"\t\tdataType: {dt}"]
        if fmt: L.append(f"\t\tformatString: {fmt}")
        L += [f"\t\tlineageTag: {gid('col', tname, c)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {c}"]
        if tname == "DimDate" and c == "Date": L.insert(len(L) - 3, "\t\tisKey")
        if c in HIDDEN: L.insert(len(L) - 3, "\t\tisHidden")
        if (tname, c) in SORT_BY: L.append(f"\t\tsortByColumn: {SORT_BY[(tname, c)]}")
        L.append("")
    types = ", ".join(f'{{"{c}", {tcol(c)[1]}}}' for c in cols)
    L += [f"\tpartition {tname} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
          f'\t\t\t\t    Source = Csv.Document(File.Contents(Text.TrimEnd(DataFolder, "\\") & "\\{fname}"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
          "\t\t\t\t    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
          f'\t\t\t\t    Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, "en-US")', "\t\t\t\tin", "\t\t\t\t    Typed", "",
          '\tannotation PBI_ResultType = Table', ""]
    return "\n".join(L)


# ----------------------------------------------------------------------------------------------- measures
F_INT, F_PCT, F_D1, F_D2, F_TXT = "#,0", "0.0%", "#,0.0", "#,0.00", None
M = []  # (folder, name, dax, format, description)
def m(folder, name, dax, fmt=F_INT, desc=""): M.append((folder, name, dax.strip(), fmt, desc))

# data context
m("0 Data context", "As Of Date", "MAX(Meta[AsOfDate])", "dd mmm yyyy", "Last date in the data (never NOW()).")
m("0 Data context", "Has Hour Precision", "SELECTEDVALUE(Meta[HasHourPrecision], FALSE())", None, "TRUE only when the source carried real timestamps.")
m("0 Data context", "Data Note", """
"Data coverage through " & FORMAT([As Of Date], "d mmm yyyy")
    & " | source: " & SWITCH(SELECTEDVALUE(Meta[DataSource]), "snapshot", "historical GitHub snapshot", "live", "locally extracted GitHub data", "unknown source")
    & " | live GitHub connection: not active"
    & " | dataset built " & FORMAT(MAX(Meta[BuiltAtUtc]), "yyyy-mm-dd hh:nn") & " UTC"
    & IF([Has Hour Precision], " | precision: hour-level", " | precision: date-only; hour durations unavailable")""", None)
# issues
m("1 Issues", "Total Issues", "COUNTROWS(Issues)")
m("1 Issues", "Open Issues", "CALCULATE(COUNTROWS(Issues), Issues[is_open] = TRUE())")
m("1 Issues", "Closed Issues", "CALCULATE(COUNTROWS(Issues), Issues[is_open] = FALSE())")
m("1 Issues", "Issue Closure Rate", "DIVIDE([Closed Issues], [Total Issues])", F_PCT)
m("1 Issues", "Assigned Issues", "CALCULATE(COUNTROWS(Issues), Issues[has_assignee] = TRUE())")
m("1 Issues", "Unassigned Issues", "[Total Issues] - [Assigned Issues]")
m("1 Issues", "Assignment Rate", "DIVIDE([Assigned Issues], [Total Issues])", F_PCT)
m("1 Issues", "Issues Closed in Period", "CALCULATE(COUNTROWS(Issues), USERELATIONSHIP(Issues[ClosedDate], DimDate[Date]), Issues[is_open] = FALSE())", F_INT, "Counted on the CLOSED date (inactive relationship).")
m("1 Issues", "Avg Issue Resolution Days", "AVERAGE(Issues[ResolutionDays])", F_D2, "Calendar-day difference of dates; open issues excluded.")
m("1 Issues", "Median Issue Resolution Days", "MEDIAN(Issues[ResolutionDays])", F_D1)
m("1 Issues", "P90 Issue Resolution Days", "PERCENTILE.INC(Issues[ResolutionDays], 0.9)", F_D1)
m("1 Issues", "Same-Day Issue Closure Share", "DIVIDE(CALCULATE(COUNTROWS(Issues), Issues[is_open] = FALSE(), Issues[ResolutionDays] = 0), [Closed Issues])", F_PCT)
m("1 Issues", "Avg Issue Resolution Hours", "IF([Has Hour Precision], AVERAGE(Issues[ResolutionHours]))", F_D1, "Blank unless real timestamps are loaded.")
m("1 Issues", "Median Issue Resolution Hours", "IF([Has Hour Precision], MEDIAN(Issues[ResolutionHours]))", F_D1)
# pull requests
m("2 Pull requests", "Total PRs", "COUNTROWS(PullRequests)")
m("2 Pull requests", "Open PRs", "CALCULATE(COUNTROWS(PullRequests), PullRequests[is_open] = TRUE())")
m("2 Pull requests", "Merged PRs", "CALCULATE(COUNTROWS(PullRequests), PullRequests[is_merged] = TRUE())")
m("2 Pull requests", "Closed Without Merge", 'CALCULATE(COUNTROWS(PullRequests), PullRequests[Outcome] = "Closed without merge")')
m("2 Pull requests", "Closed PRs", "[Merged PRs] + [Closed Without Merge]", F_INT, "Decided PRs: merged plus closed without merge.")
m("2 Pull requests", "Merge Rate", "DIVIDE([Merged PRs], [Closed PRs])", F_PCT, "Merged / decided PRs. Open PRs are NOT in the denominator (V1 divided by all PRs).")
m("2 Pull requests", "Merge Failure Rate", "DIVIDE([Closed Without Merge], [Closed PRs])", F_PCT)
m("2 Pull requests", "PRs Merged in Period", "CALCULATE(COUNTROWS(PullRequests), USERELATIONSHIP(PullRequests[MergedDate], DimDate[Date]), PullRequests[is_merged] = TRUE())", F_INT, "Counted on the MERGED date.")
m("2 Pull requests", "PRs Closed Without Merge in Period", 'CALCULATE(COUNTROWS(PullRequests), USERELATIONSHIP(PullRequests[ClosedDate], DimDate[Date]), PullRequests[Outcome] = "Closed without merge")')
m("2 Pull requests", "Avg PR Days to Merge", "AVERAGE(PullRequests[DaysToMerge])", F_D2, "Created to MERGED (V1 used created to closed, which included unmerged PRs).")
m("2 Pull requests", "Median PR Days to Merge", "MEDIAN(PullRequests[DaysToMerge])", F_D1)
m("2 Pull requests", "P90 PR Days to Merge", "PERCENTILE.INC(PullRequests[DaysToMerge], 0.9)", F_D1)
m("2 Pull requests", "Same-Day Merge Share", "DIVIDE(CALCULATE(COUNTROWS(PullRequests), PullRequests[is_merged] = TRUE(), PullRequests[DaysToMerge] = 0), [Merged PRs])", F_PCT)
m("2 Pull requests", "Avg PR Hours to Merge", "IF([Has Hour Precision], AVERAGE(PullRequests[HoursToMerge]))", F_D1, "Blank unless real timestamps are loaded.")
m("2 Pull requests", "Median PR Hours to Merge", "IF([Has Hour Precision], MEDIAN(PullRequests[HoursToMerge]))", F_D1)
m("2 Pull requests", "First PR Merge Rate", """
DIVIDE(
    CALCULATE(COUNTROWS(PullRequests), PullRequests[IsAuthorsFirstPR] = TRUE(), PullRequests[is_merged] = TRUE()),
    CALCULATE(COUNTROWS(PullRequests), PullRequests[IsAuthorsFirstPR] = TRUE(), PullRequests[is_open] = FALSE()))""", F_PCT, "Share of decided first-time PRs that were merged.")
# contributors
m("3 Contributors", "Active Contributors", "DISTINCTCOUNT(Activity[userid])", F_INT, "Distinct authors who opened an issue or PR in the selected period.")
m("3 Contributors", "New Contributors", "CALCULATE(DISTINCTCOUNT(Activity[userid]), Activity[IsFirstDay] = TRUE())", F_INT, "Active contributors whose first observed activity falls in the period.")
m("3 Contributors", "Returning Contributors", "[Active Contributors] - [New Contributors]")
m("3 Contributors", "New Contributor Share", "DIVIDE([New Contributors], [Active Contributors])", F_PCT)
m("3 Contributors", "All-Time Contributors", "DISTINCTCOUNT(Contributors[userid])", F_INT, "Not date-filtered (V1 Total Contributors behaved the same way but was presented as period-aware).")
m("3 Contributors", "Contributors Observed to Date", "VAR d = MAX(DimDate[Date]) RETURN CALCULATE(DISTINCTCOUNT(Activity[userid]), REMOVEFILTERS(DimDate), Activity[ActivityDate] <= d)")
m("3 Contributors", "Repeat Contributors", "CALCULATE(DISTINCTCOUNT(Contributors[userid]), Contributors[ActiveDays] > 1)")
m("3 Contributors", "Repeat Contributor Share", "DIVIDE([Repeat Contributors], [All-Time Contributors])", F_PCT)
m("3 Contributors", "Eligible 30d", "CALCULATE(DISTINCTCOUNT(Contributors[userid]), Contributors[Eligible30] = TRUE())", F_INT, "Contributors whose first-observed date is at least 30 days before the as-of date.")
m("3 Contributors", "Retained 30d", "CALCULATE(DISTINCTCOUNT(Contributors[userid]), Contributors[Eligible30] = TRUE(), Contributors[Retained30] = TRUE())", F_INT, "Eligible contributors with activity on a later date within 1-30 days of first observed.")
m("3 Contributors", "30-Day Retention Rate", "DIVIDE([Retained 30d], [Eligible 30d])", F_PCT)
m("3 Contributors", "Awaiting 30d Window", "[All-Time Contributors] - [Eligible 30d]", F_INT, "Excluded from the retention rate: window not yet complete.")
m("3 Contributors", "Cohort Size", "CALCULATE(SUM(CohortGrid[CohortSize]), CohortGrid[IsObserved] = TRUE())")
m("3 Contributors", "Cohort Active", "CALCULATE(SUM(CohortGrid[ActiveContributors]), CohortGrid[IsObserved] = TRUE())")
m("3 Contributors", "Cohort Retention", "DIVIDE([Cohort Active], [Cohort Size])", F_PCT, "Share of the cohort active in that calendar-week offset. Blank = week not fully observed.")
m("3 Contributors", "Contributors With Merged PR", "CALCULATE(DISTINCTCOUNT(Contributors[userid]), Contributors[PRsMerged] > 0)")
m("3 Contributors", "PR Authors", "CALCULATE(DISTINCTCOUNT(Contributors[userid]), Contributors[PRsOpened] > 0)")
m("3 Contributors", "Median Days to First Merge", "MEDIAN(Contributors[DaysFirstObservedToFirstMerge])", F_D1, "First observed activity to first merged PR (calendar days).")
m("3 Contributors", "Avg Days to First Merge", "AVERAGE(Contributors[DaysFirstObservedToFirstMerge])", F_D2)
m("3 Contributors", "Median Hours First PR to Merge", "IF([Has Hour Precision], MEDIAN(Contributors[FirstMergedPRHours]))", F_D1)
m("3 Contributors", "Same-Day First Merge Share", "DIVIDE(CALCULATE(DISTINCTCOUNT(Contributors[userid]), Contributors[PRsMerged] > 0, Contributors[DaysFirstObservedToFirstMerge] = 0), [Contributors With Merged PR])", F_PCT)
# sequences (approximation)
m("4 Activity sequences (approx.)", "Contributors With 3+ Day Sequence", "CALCULATE(DISTINCTCOUNT(Contributors[userid]), Contributors[LongestSeqActiveDays] >= 3)", F_INT, "Date-grain approximation: consecutive active dates no more than 3 calendar days apart. NOT an exact 72-hour rule.")
m("4 Activity sequences (approx.)", "Avg Longest Sequence Days", "AVERAGE(Contributors[LongestSeqActiveDays])", F_D2, "Active days in each contributor's longest sequence.")
m("4 Activity sequences (approx.)", "Longest Sequence Span Days", "MAX(Contributors[LongestSeqSpanDays])", F_INT)
m("4 Activity sequences (approx.)", "Commits", "SUM(PunchCard[NumberOfCommits])", F_INT, "All-time, not date- or contributor-filterable.")
# backlog
m("5 Backlog & aging", "Issues Created To Date", "VAR d = MAX(DimDate[Date]) RETURN CALCULATE(COUNTROWS(Issues), REMOVEFILTERS(DimDate), Issues[CreatedDate] <= d)")
m("5 Backlog & aging", "Issues Closed To Date", "VAR d = MAX(DimDate[Date]) RETURN CALCULATE(COUNTROWS(FILTER(Issues, NOT ISBLANK(Issues[ClosedDate]) && Issues[ClosedDate] <= d)), REMOVEFILTERS(DimDate))")
m("5 Backlog & aging", "Open Issues at Period End", "[Issues Created To Date] - [Issues Closed To Date]", F_INT, "Open on the last day of the period (reopen history is not in the data).")
m("5 Backlog & aging", "PRs Created To Date", "VAR d = MAX(DimDate[Date]) RETURN CALCULATE(COUNTROWS(PullRequests), REMOVEFILTERS(DimDate), PullRequests[CreatedDate] <= d)")
m("5 Backlog & aging", "PRs Closed To Date", "VAR d = MAX(DimDate[Date]) RETURN CALCULATE(COUNTROWS(FILTER(PullRequests, NOT ISBLANK(PullRequests[ClosedDate]) && PullRequests[ClosedDate] <= d)), REMOVEFILTERS(DimDate))")
m("5 Backlog & aging", "Open PRs at Period End", "[PRs Created To Date] - [PRs Closed To Date]")
m("5 Backlog & aging", "Work Items Opened", "[Total Issues] + [Total PRs]", F_INT, "Issues plus PRs created in the period.")
m("5 Backlog & aging", "Work Items Closed", "[Issues Closed in Period] + [PRs Merged in Period] + [PRs Closed Without Merge in Period]", F_INT, "Issues closed plus PRs merged or closed, on the date of the event.")
m("5 Backlog & aging", "Open Work at Period End", "[Open Issues at Period End] + [Open PRs at Period End]")
m("5 Backlog & aging", "Avg Open Issue Age Days", "AVERAGE(Issues[AgeDaysAtAsOf])", F_D1, "Age at the as-of date, open issues only.")
m("5 Backlog & aging", "Oldest Open Issue Age Days", "MAX(Issues[AgeDaysAtAsOf])", F_INT)
m("5 Backlog & aging", "Open Issues Older Than 30 Days", "CALCULATE(COUNTROWS(Issues), Issues[is_open] = TRUE(), Issues[AgeDaysAtAsOf] > 30)")
m("5 Backlog & aging", "Open PRs Older Than 30 Days", "CALCULATE(COUNTROWS(PullRequests), PullRequests[is_open] = TRUE(), PullRequests[AgeDaysAtAsOf] > 30)")
# narrative text measures
m("6 Narrative", "Takeaway Overview", """
FORMAT([Active Contributors], "#,0") & " contributors opened " & FORMAT([Total Issues] + [Total PRs], "#,0") & " issues and pull requests; "
    & FORMAT([New Contributor Share], "0%") & " were first observed in this dataset during the selected period.\"""", None)
m("6 Narrative", "Takeaway Contributors", """
IF([Eligible 30d] = 0, "No contributor has a complete 30-day window yet.",
    FORMAT([30-Day Retention Rate], "0%") & " of contributors with a complete 30-day window came back within 30 days (" & [Retained 30d] & " of " & [Eligible 30d] & "); "
    & [Awaiting 30d Window] & " are still inside their window and are not counted.")""", None)
m("6 Narrative", "Takeaway Pull Requests", """
FORMAT([Merge Rate], "0%") & " of decided pull requests were merged. Median time to merge: " & IF(ISBLANK([Median PR Days to Merge]), "n/a", FORMAT([Median PR Days to Merge], "0.0") & " day(s)")
    & IF([Has Hour Precision], "", " (date precision)") & "; " & FORMAT([Same-Day Merge Share], "0%") & " of merged PRs were merged the day they were opened.\"""", None)
m("6 Narrative", "Takeaway Backlog", """
FORMAT([Open Issues], "#,0") & " issues and " & FORMAT([Open PRs], "#,0") & " pull requests are open; the oldest open issue is "
    & FORMAT([Oldest Open Issue Age Days], "0") & " days old and " & FORMAT([Open Issues Older Than 30 Days], "#,0") & " open issues are older than 30 days.\"""", None)
m("6 Narrative", "Takeaway Issues", """
FORMAT([Issue Closure Rate], "0%") & " of issues are closed (" & FORMAT([Closed Issues], "#,0") & " of " & FORMAT([Total Issues], "#,0") & "). Median time to close: "
    & IF(ISBLANK([Median Issue Resolution Days]), "n/a", FORMAT([Median Issue Resolution Days], "0.0") & " day(s)") & IF([Has Hour Precision], "", " (date precision)")
    & "; " & FORMAT([Assignment Rate], "0%") & " of issues have an assignee.\"""", None)
m("6 Narrative", "Takeaway Sequences", """
FORMAT([Contributors With 3+ Day Sequence], "#,0") & " contributors have a run of 3 or more active days (gaps up to 3 calendar days). This is a date-grain approximation, not an exact 72-hour streak.\"""", None)

# ----------------------------------------------------------------------------------------------- relationships
REL = [("Issues", "CreatedDate", "DimDate", "Date", True), ("Issues", "ClosedDate", "DimDate", "Date", False),
       ("PullRequests", "CreatedDate", "DimDate", "Date", True), ("PullRequests", "MergedDate", "DimDate", "Date", False),
       ("PullRequests", "ClosedDate", "DimDate", "Date", False), ("Activity", "ActivityDate", "DimDate", "Date", True),
       ("Issues", "userid", "Contributors", "userid", True), ("PullRequests", "userid", "Contributors", "userid", True),
       ("Activity", "userid", "Contributors", "userid", True)]


def model_files():
    out = {}
    out["definition.pbism"] = json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
                                          "version": "4.2", "settings": {}}, indent=2)
    out[".platform"] = json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
                                   "metadata": {"type": "SemanticModel", "displayName": NAME}, "config": {"version": "2.0", "logicalId": gid("model")}}, indent=2)
    out["definition/database.tmdl"] = "database\n\tcompatibilityLevel: 1600\n"
    refs = "\n".join(f"ref table {t}" for t, _ in TABLES) + "\nref table _Measures\nref expression DataFolder\n"
    out["definition/model.tmdl"] = ("model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tdiscourageImplicitMeasures\n\tannotation __PBI_TimeIntelligenceEnabled = 0\n\n" + refs)
    snapshot_folder = os.path.join(ROOT, "data", "model_snapshot").rstrip("\\/") + "\\"
    out["definition/expressions.tmdl"] = ("/// Folder holding the model CSVs (data/model_snapshot or data/model_live). Set with scripts/set_data_folder.py or Transform data > Manage parameters.\n"
        f'expression DataFolder = "{snapshot_folder}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]\n'
        f"\tlineageTag: {gid('expr', 'DataFolder')}\n")
    out["definition/relationships.tmdl"] = "\n".join(
        f"relationship {gid('rel', a, b, c, d)}\n" + ("\tisActive: false\n" if not act else "") + f"\tfromColumn: {a}.{b}\n\ttoColumn: {c}.{d}\n" for a, b, c, d, act in REL)
    for t, f in TABLES:
        out[f"definition/tables/{t}.tmdl"] = table_tmdl(t, f)
    # measures table
    L = ["table _Measures", f"\tlineageTag: {gid('table', '_Measures')}", ""]
    for folder, name, dax, fmt, desc in M:
        if desc: L.append(f"\t/// {desc}")
        if "\n" in dax:
            L.append(f"\tmeasure '{name}' =")
            L += ["\t\t\t" + ln for ln in dax.split("\n")]
        else:
            L.append(f"\tmeasure '{name}' = {dax}")
        if fmt: L.append(f"\t\tformatString: {fmt}")
        L += [f"\t\tdisplayFolder: {folder}", f"\t\tlineageTag: {gid('measure', name)}", ""]
    L += ["\tcolumn Placeholder", "\t\tdataType: string", "\t\tisHidden", f"\t\tlineageTag: {gid('col', '_Measures', 'Placeholder')}",
          "\t\tsummarizeBy: none", "\t\tsourceColumn: Placeholder", "",
          "\tpartition _Measures = m", "\t\tmode: import", "\t\tsource = #table(type table [Placeholder = text], {})", ""]
    out["definition/tables/_Measures.tmdl"] = "\n".join(L)
    return out


# ----------------------------------------------------------------------------------------------- report
SCH = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
lit = lambda v: {"expr": {"Literal": {"Value": v}}}
S = lambda s: lit("'" + s.replace("'", "''") + "'")
def col(e, p): return {"Column": {"Expression": {"SourceRef": {"Entity": e}}, "Property": p}}
def mea(n): return {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": n}}
def proj(f):
    k = next(iter(f)); ent = f[k]["Expression"]["SourceRef"]["Entity"]; prop = f[k]["Property"]
    return {"field": f, "queryRef": f"{ent}.{prop}", "nativeQueryRef": prop}
def C(e, p): return proj(col(e, p))
def Me(n): return proj(mea(n))

PAGES = []
class Page:
    def __init__(self, key, title, headline_measure, intro):
        self.key, self.title, self.visuals, self.z = key, title, [], 0
        PAGES.append(self)
        self.text("title", 24, 10, 760, 36, title, 22, True)
        self.text("intro", 24, 46, 900, 24, intro, 11, False, "#5A6372")
        self.add("takeaway", "card", 24, 74, 900, 36, {"Values": [Me(headline_measure)]}, objects={
            "labels": [{"properties": {"fontSize": lit("12D"), "color": {"solid": {"color": S("#1F3A5F")}}}}],
            "categoryLabels": [{"properties": {"show": lit("false")}}]})
        self.add("note", "card", 24, 684, 1232, 28, {"Values": [Me("Data Note")]}, objects={
            "labels": [{"properties": {"fontSize": lit("9D"), "color": {"solid": {"color": S("#5A6372")}}}}],
            "categoryLabels": [{"properties": {"show": lit("false")}}]})
    def add(self, key, vtype, x, y, w, h, roles, title=None, objects=None, sort=None, vco=None):
        self.z += 1
        v = {"visualType": vtype, "query": {"queryState": {r: {"projections": p} for r, p in roles.items()}},
             "drillFilterOtherVisuals": True}
        if sort: v["query"]["sortDefinition"] = {"sort": [{"field": f, "direction": d} for f, d in sort], "isDefaultSort": True}
        if objects: v["objects"] = objects
        co = dict(vco or {})
        if title: co["title"] = [{"properties": {"show": lit("true"), "text": S(title), "fontSize": lit("11D"), "bold": lit("true")}}]
        else: co["title"] = [{"properties": {"show": lit("false")}}]
        v["visualContainerObjects"] = co
        self.visuals.append({"$schema": f"{SCH}/visualContainer/2.9.0/schema.json", "name": hid(self.key, key),
                             "position": {"x": x, "y": y, "z": self.z, "height": h, "width": w, "tabOrder": self.z}, "visual": v})
    def text(self, key, x, y, w, h, txt, size, bold, color="#1B2330"):
        self.z += 1
        ts = {"fontSize": f"{size}pt", "color": color}
        if bold: ts["fontWeight"] = "bold"
        self.visuals.append({"$schema": f"{SCH}/visualContainer/2.9.0/schema.json", "name": hid(self.key, key),
                             "position": {"x": x, "y": y, "z": self.z, "height": h, "width": w, "tabOrder": self.z},
                             "visual": {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": txt, "textStyle": ts}]}]}}]},
                                        "drillFilterOtherVisuals": True}})
    def kpis(self, names):
        w = int((1232 - 12 * (len(names) - 1)) / len(names))
        for i, n in enumerate(names):
            self.add(f"kpi{i}", "card", 24 + i * (w + 12), 118, w, 78, {"Values": [Me(n)]}, objects={
                "labels": [{"properties": {"fontSize": lit("24D")}}], "categoryLabels": [{"properties": {"fontSize": lit("10D")}}]},
                vco={"background": [{"properties": {"show": lit("true"), "color": {"solid": {"color": S("#FFFFFF")}}}}]})
    def date_slicer(self):
        self.add("dateslicer", "slicer", 944, 10, 312, 96, {"Values": [C("DimDate", "Date")]}, objects={
            "data": [{"properties": {"mode": S("Between")}}], "header": [{"properties": {"show": lit("true"), "text": S("Period (created / activity date)")}}]})


def heat(measure_name):
    return {"backColor": {"solid": {"color": {"expr": {"FillRule": {"Input": mea(measure_name), "FillRule": {"linearGradient2": {
        "min": {"color": {"Literal": {"Value": "'#FFFFFF'"}}}, "max": {"color": {"Literal": {"Value": "'#2E75B6'"}}},
        "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}}}}}}}


def build_pages():
    PAGES.clear()
    # 1 Overview
    p = Page("overview", "Project pulse", "Takeaway Overview", "Work intake and outcomes. 'New' contributors are first observed in this dataset, not necessarily first-ever.")
    p.date_slicer(); p.kpis(["Total Issues", "Total PRs", "Active Contributors", "New Contributor Share", "Merge Rate"])
    p.add("weekly", "clusteredColumnChart", 24, 208, 620, 230, {"Category": [C("DimDate", "WeekStart")], "Y": [Me("Total Issues"), Me("Total PRs")]}, "Issues and PRs opened per week")
    p.add("newret", "lineChart", 656, 208, 600, 230, {"Category": [C("DimDate", "WeekStart")], "Y": [Me("New Contributors"), Me("Returning Contributors")]}, "New vs returning contributors per week")
    p.add("outcome", "donutChart", 24, 450, 300, 224, {"Category": [C("PullRequests", "Outcome")], "Y": [Me("Total PRs")]}, "How pull requests end")
    p.add("issuestate", "donutChart", 336, 450, 300, 224, {"Category": [C("Issues", "state")], "Y": [Me("Total Issues")]}, "Issue state")
    p.add("flow", "lineChart", 648, 450, 608, 224, {"Category": [C("DimDate", "WeekStart")], "Y": [Me("Open Work at Period End")]}, "Open work at the end of each week")
    # 2 Contributors
    p = Page("contributors", "Contributor acquisition and retention", "Takeaway Contributors", "New = first observed in this dataset, not necessarily first-ever. Cohort and retention visuals ignore the period slicer by design.")
    p.date_slicer(); p.kpis(["All-Time Contributors", "New Contributors", "Returning Contributors", "30-Day Retention Rate", "Contributors With Merged PR"])
    p.add("acq", "columnChart", 24, 208, 620, 230, {"Category": [C("DimDate", "WeekStart")], "Y": [Me("New Contributors"), Me("Returning Contributors")]}, "Active contributors per week: new vs returning")
    p.add("cum", "lineChart", 656, 208, 600, 230, {"Category": [C("DimDate", "WeekStart")], "Y": [Me("Contributors Observed to Date")]}, "Contributors observed to date")
    p.add("cohort", "pivotTable", 24, 450, 700, 224, {"Rows": [C("CohortGrid", "CohortWeek")], "Columns": [C("CohortGrid", "WeeksSinceCohort")], "Values": [Me("Cohort Retention")]},
          "Weekly cohort retention (share of cohort active, by weeks since first week)", objects={"values": [{"properties": heat("Cohort Retention"), "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": "_Measures.Cohort Retention"}}]})
    p.add("top", "tableEx", 736, 450, 520, 224, {"Values": [C("Contributors", "user"), C("Contributors", "FirstObservedDate"), C("Contributors", "ActiveDays"), C("Contributors", "IssuesOpened"), C("Contributors", "PRsOpened"), C("Contributors", "PRsMerged")]},
          "Most active contributors", sort=[(col("Contributors", "ActiveDays"), "Descending")])
    # 3 Pull requests
    p = Page("prs", "Pull requests: outcomes and speed", "Takeaway Pull Requests", "Merge rate uses decided PRs only (open PRs excluded). Durations are created-to-merged; at date precision a same-day merge is 0 days.")
    p.date_slicer(); p.kpis(["Merged PRs", "Merge Rate", "Median PR Days to Merge", "Same-Day Merge Share", "Median Days to First Merge"])
    p.add("outcomes", "columnChart", 24, 208, 620, 230, {"Category": [C("DimDate", "WeekStart")], "Y": [Me("PRs Merged in Period"), Me("PRs Closed Without Merge in Period")]}, "PRs merged and closed without merge, by week of the event")
    p.add("dist", "clusteredColumnChart", 656, 208, 600, 230, {"Category": [C("PullRequests", "DaysToMerge")], "Y": [Me("Merged PRs")]}, "Merged PRs by days from creation to merge")
    p.add("fm", "clusteredColumnChart", 24, 450, 620, 224, {"Category": [C("Contributors", "DaysFirstObservedToFirstMerge")], "Y": [Me("Contributors With Merged PR")]}, "Contributors by days from first activity to first merged PR (all-time)")
    p.add("fmcards", "tableEx", 656, 450, 600, 224, {"Values": [C("PullRequests", "number"), C("PullRequests", "user"), C("PullRequests", "Outcome"), C("PullRequests", "CreatedDate"), C("PullRequests", "DaysToMerge")]}, "Pull requests", sort=[(col("PullRequests", "number"), "Descending")])
    # 4 Issues (V1 'Issue Analysis' preserved and corrected)
    p = Page("issues", "Issue analysis", "Takeaway Issues", "Counts follow the created date; closures are counted on the closed date. Resolution time is a calendar-day difference of dates.")
    p.date_slicer(); p.kpis(["Total Issues", "Open Issues", "Issue Closure Rate", "Median Issue Resolution Days", "Assignment Rate"])
    p.add("iweekly", "clusteredColumnChart", 24, 208, 620, 230, {"Category": [C("DimDate", "WeekStart")], "Y": [Me("Total Issues"), Me("Issues Closed in Period")]}, "Issues opened vs closed per week")
    p.add("ires", "clusteredColumnChart", 656, 208, 600, 230, {"Category": [C("Issues", "ResolutionDays")], "Y": [Me("Closed Issues")]}, "Closed issues by days to resolution")
    p.add("iassign", "donutChart", 24, 450, 300, 224, {"Category": [C("Issues", "has_assignee")], "Y": [Me("Total Issues")]}, "Assigned (true) vs unassigned (false)")
    p.add("itable", "tableEx", 336, 450, 920, 224, {"Values": [C("Issues", "number"), C("Issues", "title"), C("Issues", "user"), C("Issues", "state"), C("Issues", "CreatedDate"), C("Issues", "ClosedDate"), C("Issues", "ResolutionDays")]},
          "Issues", sort=[(col("Issues", "number"), "Descending")])
    # 5 Backlog
    p = Page("backlog", "Open work and aging", "Takeaway Backlog", "Aging is measured at the data as-of date. Backlog history is reconstructed from created and closed dates (reopened items cannot be reconstructed).")
    p.date_slicer(); p.kpis(["Open Issues", "Open PRs", "Avg Open Issue Age Days", "Oldest Open Issue Age Days", "Open Issues Older Than 30 Days"])
    p.add("backlogtrend", "lineChart", 24, 208, 620, 230, {"Category": [C("DimDate", "WeekStart")], "Y": [Me("Open Issues at Period End"), Me("Open PRs at Period End")]}, "Open issues and PRs at the end of each week")
    p.add("openedclosed", "clusteredColumnChart", 656, 208, 600, 230, {"Category": [C("DimDate", "WeekStart")], "Y": [Me("Work Items Opened"), Me("Work Items Closed")]}, "Work items (issues + PRs) opened vs closed per week")
    p.add("ageissues", "clusteredColumnChart", 24, 450, 300, 224, {"Category": [C("Issues", "AgeBucket")], "Y": [Me("Open Issues")]}, "Open issues by age")
    p.add("agepr", "clusteredColumnChart", 336, 450, 300, 224, {"Category": [C("PullRequests", "AgeBucket")], "Y": [Me("Open PRs")]}, "Open PRs by age")
    p.add("oldest", "tableEx", 648, 450, 608, 224, {"Values": [C("Issues", "number"), C("Issues", "title"), C("Issues", "user"), C("Issues", "CreatedDate"), C("Issues", "AgeDaysAtAsOf")]},
          "Oldest open issues (closed issues have no age)", sort=[(col("Issues", "AgeDaysAtAsOf"), "Descending")])
    # 5 Sequences
    p = Page("sequences", "Activity sequences (date-grain approximation)", "Takeaway Sequences", "A sequence is a run of active dates where each date is at most 3 calendar days after the previous one. Date-only data cannot support an exact 72-hour rule.")
    p.kpis(["Contributors With 3+ Day Sequence", "Avg Longest Sequence Days", "Longest Sequence Span Days", "Repeat Contributors", "All-Time Contributors"])
    p.add("seqdist", "clusteredColumnChart", 24, 208, 620, 466, {"Category": [C("Contributors", "LongestSeqBucket")], "Y": [Me("All-Time Contributors")]}, "Contributors by length of longest sequence (active days)")
    p.add("punch", "pivotTable", 656, 208, 600, 466, {"Rows": [C("PunchCard", "DayName")], "Columns": [C("PunchCard", "HourOfDay")], "Values": [Me("Commits")]},
          "Commits by weekday and hour (all-time; not filterable)", objects={"values": [{"properties": heat("Commits"), "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": "_Measures.Commits"}}]})
    # 6 About
    p = Page("about", "About this report", "Data Note", "Definitions, assumptions and known limitations of Version 2.0.")
    notes = [("Contributor", "Anyone who opened an issue or a pull request. Commit-only authors, commenters and reviewers are not in the data. Bot accounts cannot be identified at date precision."),
             ("First observed", "The earliest issue/PR creation date for an author in this dataset. This is not proof of their first-ever contribution unless the snapshot covers the repository's full history."),
             ("Weekly cohort", "Contributors grouped by the Monday-based week of first observed activity. A calendar week counts as observed only when it has fully elapsed at the as-of date."),
             ("30-day retention", "An eligible contributor (first observed 30 or more days before the as-of date) is retained if active on a later date within 1 to 30 days of the first observed date. Contributors still inside their window are excluded, not counted as lost."),
             ("Merge rate", "Merged PRs divided by decided PRs (merged plus closed without merge). V1 divided by all PRs including open ones."),
             ("Durations", "At date precision, durations are differences of calendar dates, so hours are unavailable and same-day events are 0 days. Hour-level measures stay blank until real timestamps are loaded (scripts/extract_github.py)."),
             ("Activity sequences", "Approximation: consecutive active dates with a gap of at most 3 calendar days. A 3-calendar-day gap can span 49 to 95 hours, so this is not the exact 72-hour rule."),
             ("Not available", "State history (reopens), reviewers, comment authors, labels (V1 snapshot), commit-level data (punch card is an all-time aggregate).")]
    y = 118
    for i, (h, t) in enumerate(notes):
        p.text(f"h{i}", 24, y, 220, 60, h, 11, True)
        p.text(f"t{i}", 250, y, 1000, 60, t, 10, False, "#2B3340"); y += 70
    return PAGES


def report_files():
    pages = build_pages(); out = {}
    out["definition.pbir"] = json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
                                         "version": "4.0", "datasetReference": {"byPath": {"path": f"../{SM}"}}}, indent=2)
    out[".platform"] = json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
                                   "metadata": {"type": "Report", "displayName": NAME}, "config": {"version": "2.0", "logicalId": gid("report")}}, indent=2)
    out["definition/version.json"] = json.dumps({"$schema": f"{SCH}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"}, indent=2)
    out["definition/report.json"] = json.dumps({"$schema": f"{SCH}/report/3.3.0/schema.json",
        "themeCollection": {"baseTheme": {"name": "CY24SU10", "reportVersionAtImport": {"visual": "1.8.50", "report": "2.0.50", "page": "1.3.50"}, "type": "SharedResources"}},
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized"}}, indent=2)
    names = [hid("page", p.key) for p in pages]
    out["definition/pages/pages.json"] = json.dumps({"$schema": f"{SCH}/pagesMetadata/1.0.0/schema.json", "pageOrder": names, "activePageName": names[0]}, indent=2)
    for p, n in zip(pages, names):
        out[f"definition/pages/{n}/page.json"] = json.dumps({"$schema": f"{SCH}/page/2.1.0/schema.json", "name": n, "displayName": p.title,
            "displayOption": "FitToPage", "height": 720, "width": 1280,
            "objects": {"background": [{"properties": {"color": {"solid": {"color": S("#F3F5F8")}}, "transparency": lit("0D")}}]}}, indent=2)
        for v in p.visuals:
            out[f"definition/pages/{n}/visuals/{v['name']}/visual.json"] = json.dumps(v, indent=2)
    return out


def write_all():
    if os.path.exists(PBIP): shutil.rmtree(PBIP)
    for sub, files in ((SM, model_files()), (RP, report_files())):
        for rel, content in files.items():
            path = os.path.join(PBIP, sub, rel); os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "w", encoding="utf-8", newline="\n").write(content if content.endswith("\n") else content + "\n")
    open(os.path.join(PBIP, f"{NAME}.pbip"), "w").write(json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": RP}}], "settings": {"enableAutoRecovery": True}}, indent=2) + "\n")
    print(f"wrote {PBIP}: {len(M)} measures, {len(TABLES)+1} tables, {len(REL)} relationships, {len(PAGES)} pages, {sum(len(p.visuals) for p in PAGES)} visuals")


if __name__ == "__main__":
    write_all()
