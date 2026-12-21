#!/usr/bin/env python3
"""Build the model-ready CSVs for open-source-repo-analysis V2.

    python scripts/build_dataset.py --source snapshot   # V1 data extracted from the V1 PBIX (date precision)
    python scripts/build_dataset.py --source live       # data/live/*.csv from extract_github.py (second precision)

Outputs go to data/model_<source>/ . Everything the Power BI model needs that is not a plain count
(first-observed, cohorts, retention eligibility, sequences, first merge, aging) is computed HERE so it can be
tested; the Power BI model only imports these tables and defines measures on top of them.

Principles
 * No timestamp is ever invented. Date-only sources get TimestampPrecision = 'Day' and every hour-level
   column is left EMPTY for them.
 * 'As-of' date is derived from the data (or extraction metadata), never from NOW().
"""
import argparse, json, os, sys
from datetime import datetime, timezone, timedelta
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PIPELINE_VERSION = "2.0.0"
SEQ_GAP_DAYS = 3          # date-grain approximation of the 72-hour rule (see docs)
RETENTION_DAYS = 30
AGE_BUCKETS = [(0, 3, "0-3 days"), (4, 7, "4-7 days"), (8, 14, "8-14 days"), (15, 30, "15-30 days"), (31, 10**6, "31+ days")]
INT_COLS = {"ResolutionDays", "AgeDaysAtAsOf", "AgeBucketSort", "DaysToMerge", "DaysToClose", "DaysFirstObservedToFirstMerge",
            "FirstMergedPRDays", "comments", "LongestSeqBucketSort"}
SEQ_BUCKETS = [(1, 1, "1 day"), (2, 2, "2 days"), (3, 4, "3-4 days"), (5, 9, "5-9 days"), (10, 10**6, "10+ days")]


def bucket(v, table):
    if pd.isna(v):
        return (np.nan, np.nan)
    for i, (lo, hi, label) in enumerate(table, 1):
        if lo <= v <= hi:
            return (label, i)
    return (np.nan, np.nan)


def to_ts(series):
    """Parse ISO or date-only strings to naive-UTC timestamps (NaT where empty)."""
    return pd.to_datetime(series, utc=True, errors="coerce").dt.tz_localize(None)


def load_snapshot():
    d = os.path.join(ROOT, "data", "v1_snapshot")
    i = pd.read_csv(os.path.join(d, "issues.csv"), dtype=str)
    p = pd.read_csv(os.path.join(d, "pull_requests.csv"), dtype=str)
    issues = pd.DataFrame({
        "number": i.number, "title": i.title, "user": i.user, "userid": i.userid, "user_type": np.nan,
        "state": i.state, "state_reason": np.nan, "has_assignee": i.assignee.notna(),  # V1 stored an unexpanded Record
        "comments": i.comments, "labels": np.nan,
        "created_at": i.Created_date, "updated_at": i.Updated_date, "closed_at": i.Closed_date})
    prs = pd.DataFrame({
        "number": p.number, "title": p.title, "user": p.user, "userid": p.userid, "user_type": np.nan,
        "state": p.state, "has_assignee": p.assigned_user.notna(),
        "created_at": p.Created_date, "updated_at": p.Updated_date, "closed_at": p.Closed_date, "merged_at": p.Merged_date})
    punch = pd.read_csv(os.path.join(d, "punch_card.csv"))
    punch["Source"] = "V1 snapshot (GitHub punch-card statistic)"
    return issues, prs, punch, None


def load_live(live_dir=None):
    d = live_dir or os.path.join(ROOT, "data", "live")
    need = ["issues.csv", "pull_requests.csv", "extraction_meta.json"]
    missing = [n for n in need if not os.path.exists(os.path.join(d, n))]
    if missing:
        sys.exit(f"Missing {missing} in data/live. Run scripts/extract_github.py first (needs GITHUB_TOKEN).")
    meta = json.load(open(os.path.join(d, "extraction_meta.json")))
    if meta.get("partial"):
        sys.exit("data/live was produced with --max-pages (partial). Re-run the extractor without it.")
    i = pd.read_csv(os.path.join(d, "issues.csv"), dtype=str)
    p = pd.read_csv(os.path.join(d, "pull_requests.csv"), dtype=str)
    i["has_assignee"] = i.assignee.notna()
    p["has_assignee"] = p.assignee.notna()
    for col in ("labels", "state_reason"):
        if col not in i: i[col] = np.nan
    commits_path = os.path.join(d, "commits.csv")
    punch = None
    if os.path.exists(commits_path):
        c = pd.read_csv(commits_path, dtype=str)
        t = to_ts(c.authored_at)
        punch = (pd.DataFrame({"DayOfWeek": (t.dt.day_of_week + 1) % 7, "HourOfDay": t.dt.hour})
                 .value_counts().rename("NumberOfCommits").reset_index())
        full = pd.MultiIndex.from_product([range(7), range(24)], names=["DayOfWeek", "HourOfDay"]).to_frame(index=False)
        punch = full.merge(punch, how="left").fillna({"NumberOfCommits": 0}).astype({"NumberOfCommits": int})
        punch["Source"] = "Commits authored_at (UTC), Sunday=0"
    return i[[c for c in i.columns]], p, punch, meta


def monday(d):
    return d - pd.to_timedelta(d.dt.day_of_week, unit="D")


def fmt_dt(s):
    return s.dt.strftime("%Y-%m-%d %H:%M:%S")


def fmt_d(s):
    return s.dt.strftime("%Y-%m-%d")


def build(source, live_dir=None, out_dir=None):
    issues, prs, punch, meta = load_snapshot() if source == "snapshot" else load_live(live_dir)
    out = out_dir or os.path.join(ROOT, "data", f"model_{source}")
    os.makedirs(out, exist_ok=True)

    # ---- timestamps ------------------------------------------------------------------------------
    raw_text = pd.concat([issues[["created_at", "updated_at", "closed_at"]].stack(),
                          prs[["created_at", "updated_at", "closed_at", "merged_at"]].stack()]).dropna()
    precision = "Day" if (raw_text.str.len() <= 10).all() else "Second"
    hours_ok = precision == "Second"
    for df, cols in ((issues, ["created_at", "updated_at", "closed_at"]), (prs, ["created_at", "updated_at", "closed_at", "merged_at"])):
        for c in cols:
            df[c + "_ts"] = to_ts(df[c])
            df[c.replace("_at", "Date").replace("created", "Created").replace("updated", "Updated")
                .replace("closed", "Closed").replace("merged", "Merged")] = df[c + "_ts"].dt.normalize()
    for df in (issues, prs):
        df["number"] = df["number"].astype(int)
        df["TimestampPrecision"] = precision

    all_dates = pd.concat([issues[["CreatedDate", "UpdatedDate", "ClosedDate"]].stack(),
                           prs[["CreatedDate", "UpdatedDate", "ClosedDate", "MergedDate"]].stack()])
    as_of = all_dates.max()
    if meta:
        as_of = max(as_of, pd.Timestamp(meta["extracted_at_utc"]).tz_localize(None).normalize())

    # ---- issues ---------------------------------------------------------------------------------------
    issues["is_open"] = issues.state.eq("open")
    issues["comments"] = pd.to_numeric(issues.comments).astype("Int64")
    issues["ResolutionDays"] = (issues.ClosedDate - issues.CreatedDate).dt.days.astype("Int64")
    issues["ResolutionHours"] = ((issues.closed_at_ts - issues.created_at_ts).dt.total_seconds() / 3600).round(2) if hours_ok else np.nan
    issues["AgeDaysAtAsOf"] = np.where(issues.is_open, (as_of - issues.CreatedDate).dt.days, np.nan)
    ab = issues.AgeDaysAtAsOf.map(lambda v: bucket(v, AGE_BUCKETS))
    issues["AgeBucket"], issues["AgeBucketSort"] = ab.str[0], ab.str[1]

    # ---- pull requests ---------------------------------------------------------------------------
    prs["Outcome"] = np.where(prs.merged_at_ts.notna(), "Merged", np.where(prs.state.eq("closed"), "Closed without merge", "Open"))
    prs["is_merged"] = prs.Outcome.eq("Merged")
    prs["is_open"] = prs.Outcome.eq("Open")
    prs["DaysToMerge"] = (prs.MergedDate - prs.CreatedDate).dt.days.astype("Int64")
    prs["HoursToMerge"] = ((prs.merged_at_ts - prs.created_at_ts).dt.total_seconds() / 3600).round(2) if hours_ok else np.nan
    prs["DaysToClose"] = (prs.ClosedDate - prs.CreatedDate).dt.days.astype("Int64")
    prs["AgeDaysAtAsOf"] = np.where(prs.is_open, (as_of - prs.CreatedDate).dt.days, np.nan)
    ab = prs.AgeDaysAtAsOf.map(lambda v: bucket(v, AGE_BUCKETS))
    prs["AgeBucket"], prs["AgeBucketSort"] = ab.str[0], ab.str[1]
    order = prs.sort_values(["created_at_ts", "number"])
    prs["IsAuthorsFirstPR"] = prs.index.isin(order.groupby("userid").head(1).index)

    # ---- activity (author-side events: issue opened, PR opened) -----------------------------------
    act = pd.concat([
        pd.DataFrame({"userid": issues.userid, "user": issues.user, "ActivityAt": issues.created_at_ts, "ActivityType": "Issue opened", "Number": issues.number}),
        pd.DataFrame({"userid": prs.userid, "user": prs.user, "ActivityAt": prs.created_at_ts, "ActivityType": "PR opened", "Number": prs.number})],
        ignore_index=True)
    act["ActivityDate"] = act.ActivityAt.dt.normalize()
    first = act.groupby("userid").ActivityDate.min().rename("FirstObservedDate")
    act = act.join(first, on="userid")
    act["CohortWeek"] = monday(act.FirstObservedDate)
    act["ActivityWeek"] = monday(act.ActivityDate)
    act["WeeksSinceCohort"] = ((act.ActivityWeek - act.CohortWeek).dt.days // 7).astype(int)
    act["DaysSinceFirst"] = (act.ActivityDate - act.FirstObservedDate).dt.days
    act["IsFirstDay"] = act.ActivityDate.eq(act.FirstObservedDate)
    act = act.sort_values(["ActivityAt", "userid", "Number"]).reset_index(drop=True)

    # ---- contributors -----------------------------------------------------------------------------
    rows = []
    merged = prs[prs.is_merged].sort_values(["merged_at_ts", "number"])
    for uid, g in act.groupby("userid"):
        dates = sorted(g.ActivityDate.unique())
        f = dates[0]
        eligible = (as_of - f).days >= RETENTION_DAYS
        retained = any(1 <= (d - f).days <= RETENTION_DAYS for d in dates)
        # date-grain activity sequences: break when the gap between consecutive ACTIVE dates exceeds SEQ_GAP_DAYS
        seqs, cur = [], [dates[0]]
        for a, b in zip(dates, dates[1:]):
            if (b - a).days > SEQ_GAP_DAYS:
                seqs.append(cur); cur = [b]
            else:
                cur.append(b)
        seqs.append(cur)
        best = max(seqs, key=lambda s: (len(s), (s[-1] - s[0]).days))
        types_first = set(g[g.ActivityDate == f].ActivityType)
        first_type = "Issue and PR (same day)" if len(types_first) > 1 else next(iter(types_first))
        m = merged[merged.userid == uid]
        r = {"userid": uid, "user": g.user.iloc[0], "FirstObservedDate": f, "CohortWeek": f - timedelta(days=f.weekday()),
             "FirstActivityType": first_type, "LastActiveDate": dates[-1], "ActiveDays": len(dates),
             "IssuesOpened": int((g.ActivityType == "Issue opened").sum()), "PRsOpened": int((g.ActivityType == "PR opened").sum()),
             "PRsMerged": len(m), "Eligible30": eligible, "Retained30": bool(retained and eligible),
             "SequenceCount": len(seqs), "LongestSeqActiveDays": len(best), "LongestSeqSpanDays": (best[-1] - best[0]).days + 1}
        if len(m):
            fm = m.iloc[0]
            r.update(FirstPRCreatedDate=prs[prs.userid == uid].CreatedDate.min(), FirstMergedDate=fm.MergedDate,
                     DaysFirstObservedToFirstMerge=(fm.MergedDate - f).days, FirstMergedPRDays=int(fm.DaysToMerge),
                     FirstMergedPRHours=fm.HoursToMerge if hours_ok else np.nan)
        rows.append(r)
    contrib = pd.DataFrame(rows)
    ut = pd.concat([issues[["userid", "user_type"]], prs[["userid", "user_type"]]]).dropna().drop_duplicates("userid").set_index("userid").user_type
    contrib["user_type"] = contrib.userid.map(ut)
    is_bot_name = contrib.user.str.lower().str.endswith("[bot]")
    contrib["IsBot"] = np.where(contrib.user_type.eq("Bot") | is_bot_name, "Yes", np.where(contrib.user_type.notna(), "No", "Unknown"))
    contrib["Segment"] = np.where(contrib.ActiveDays > 1, "Repeat (2+ active days)", "One-time (1 active day)")
    sb = contrib.LongestSeqActiveDays.map(lambda v: bucket(v, SEQ_BUCKETS))
    contrib["LongestSeqBucket"], contrib["LongestSeqBucketSort"] = sb.str[0], sb.str[1]

    # ---- cohort grid (weekly cohorts x calendar-week offset) ---------------------------------------
    size = contrib.groupby("CohortWeek").userid.nunique().rename("CohortSize")
    cnt = act.groupby(["CohortWeek", "WeeksSinceCohort"]).userid.nunique().rename("ActiveContributors")
    last_week = monday(pd.Series([as_of])).iloc[0]
    grid = []
    for cw, n in size.items():
        for w in range(0, int((last_week - cw).days // 7) + 1):
            week_start = cw + timedelta(days=7 * w)
            grid.append({"CohortWeek": cw, "WeeksSinceCohort": w, "CohortSize": int(n),
                         "ActiveContributors": int(cnt.get((cw, w), 0)),
                         "IsObserved": bool(week_start + timedelta(days=6) <= as_of)})  # week fully elapsed
    grid = pd.DataFrame(grid)

    # ---- date dimension, meta ------------------------------------------------------------------
    start = min(issues.CreatedDate.min(), prs.CreatedDate.min())
    d = pd.DataFrame({"Date": pd.date_range(start, as_of, freq="D")})
    d["Year"] = d.Date.dt.year
    d["MonthNum"] = d.Date.dt.month
    d["MonthName"] = d.Date.dt.strftime("%b")
    d["YearMonth"] = d.Date.dt.strftime("%b %Y")
    d["YearMonthSort"] = d.Year * 100 + d.MonthNum
    d["WeekStart"] = monday(d.Date)
    d["WeekLabel"] = d.WeekStart.dt.strftime("%d %b")
    d["DayOfWeekNum"] = d.Date.dt.day_of_week + 1
    d["DayName"] = d.Date.dt.strftime("%a")
    d["IsAsOfDate"] = d.Date.eq(as_of)
    refreshed = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    metadf = pd.DataFrame([{"AsOfDate": as_of, "DataSource": source, "TimestampPrecision": precision, "HasHourPrecision": hours_ok,
                            "BuiltAtUtc": refreshed, "PipelineVersion": PIPELINE_VERSION, "Repo": "steam-bell-92/python-mini-project",
                            "RetentionWindowDays": RETENTION_DAYS, "SequenceGapDays": SEQ_GAP_DAYS}])
    punch_out = punch if punch is not None else pd.DataFrame(columns=["DayOfWeek", "HourOfDay", "NumberOfCommits", "Source"])
    punch_out = punch_out.assign(DayName=punch_out.DayOfWeek.map(dict(enumerate(["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]))))

    # ---- write -------------------------------------------------------------------------------------
    def write(name, df, dt=(), dd=()):
        df = df.copy()
        for c in INT_COLS & set(df.columns):
            df[c] = pd.to_numeric(df[c]).astype("Int64")
        for c in dt:   # date-only sources: leave datetime columns EMPTY rather than show fake midnight times
            df[c] = fmt_dt(df[c]) if hours_ok else ""
        for c in dd: df[c] = fmt_d(df[c])
        df.to_csv(os.path.join(out, name), index=False)

    icols = ["number", "title", "user", "userid", "user_type", "state", "state_reason", "is_open", "has_assignee", "comments", "labels",
             "created_at_ts", "updated_at_ts", "closed_at_ts", "CreatedDate", "UpdatedDate", "ClosedDate", "TimestampPrecision",
             "ResolutionDays", "ResolutionHours", "AgeDaysAtAsOf", "AgeBucket", "AgeBucketSort"]
    pcols = ["number", "title", "user", "userid", "user_type", "state", "Outcome", "is_merged", "is_open", "has_assignee", "IsAuthorsFirstPR",
             "created_at_ts", "updated_at_ts", "closed_at_ts", "merged_at_ts", "CreatedDate", "UpdatedDate", "ClosedDate", "MergedDate",
             "TimestampPrecision", "DaysToMerge", "HoursToMerge", "DaysToClose", "AgeDaysAtAsOf", "AgeBucket", "AgeBucketSort"]
    ren = {"created_at_ts": "created_at", "updated_at_ts": "updated_at", "closed_at_ts": "closed_at", "merged_at_ts": "merged_at"}
    write("issues.csv", issues[icols].rename(columns=ren),
          dt=["created_at", "updated_at", "closed_at"], dd=["CreatedDate", "UpdatedDate", "ClosedDate"])
    write("pull_requests.csv", prs[pcols].rename(columns=ren), dt=["created_at", "updated_at", "closed_at", "merged_at"],
          dd=["CreatedDate", "UpdatedDate", "ClosedDate", "MergedDate"])
    write("activity.csv", act[["userid", "user", "ActivityAt", "ActivityDate", "ActivityType", "Number", "FirstObservedDate", "CohortWeek",
                               "ActivityWeek", "WeeksSinceCohort", "DaysSinceFirst", "IsFirstDay"]],
          dt=["ActivityAt"], dd=["ActivityDate", "FirstObservedDate", "CohortWeek", "ActivityWeek"])
    ccols = ["userid", "user", "user_type", "IsBot", "FirstObservedDate", "CohortWeek", "FirstActivityType", "LastActiveDate", "ActiveDays", "Segment",
             "IssuesOpened", "PRsOpened", "PRsMerged", "FirstPRCreatedDate", "FirstMergedDate", "DaysFirstObservedToFirstMerge", "FirstMergedPRDays",
             "FirstMergedPRHours", "Eligible30", "Retained30", "SequenceCount", "LongestSeqActiveDays", "LongestSeqSpanDays", "LongestSeqBucket", "LongestSeqBucketSort"]
    for c in ccols:
        if c not in contrib: contrib[c] = np.nan
    write("contributors.csv", contrib[ccols], dd=["FirstObservedDate", "CohortWeek", "LastActiveDate", "FirstPRCreatedDate", "FirstMergedDate"])
    write("cohort_grid.csv", grid, dd=["CohortWeek"])
    write("dim_date.csv", d, dd=["Date", "WeekStart"])
    write("meta.csv", metadf, dd=["AsOfDate"])
    punch_out.to_csv(os.path.join(out, "punch_card.csv"), index=False)
    print(f"[{source}] precision={precision} as_of={as_of.date()} issues={len(issues)} prs={len(prs)} activity={len(act)} "
          f"contributors={len(contrib)} dates={len(d)} -> {out}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["snapshot", "live"], default="snapshot")
    ap.add_argument("--live-dir"); ap.add_argument("--out-dir")
    a = ap.parse_args(); build(a.source, a.live_dir, a.out_dir)
