"""Independent validation: recompute key results with plain Python (csv + datetime, no pandas) from the RAW V1
snapshot CSVs and compare with the pipeline output and with figures read directly from the V1 PBIX audit.
Run: python scripts/test_pipeline.py   (exit code 1 on any failure)"""
import csv, os, sys, json
from datetime import date, timedelta
from collections import defaultdict
R = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
raw = lambda n: list(csv.DictReader(open(f"{R}/data/v1_snapshot/{n}.csv", encoding="utf-8")))
mod = lambda n, s="snapshot": list(csv.DictReader(open(f"{R}/data/model_{s}/{n}.csv", encoding="utf-8")))
D = lambda s: date.fromisoformat(s) if s else None
fails, checks = [], []
def check(name, got, exp):
    ok = got == exp; checks.append((name, got, exp, ok))
    if not ok: fails.append(name)

I, P = raw("issues"), raw("pull_requests")
mi, mp, mc, ma = mod("issues"), mod("pull_requests"), mod("contributors"), mod("activity")
meta = mod("meta")[0]; asof = D(meta["AsOfDate"])

# 1. V1 PBIX audit figures (read directly from the V1 file in Stage 1)
check("raw issue numbers unique", len(I), len({r["number"] for r in I}))
check("raw PR numbers unique", len(P), len({r["number"] for r in P}))
check("raw issue authors populated", sum(bool(r["userid"]) for r in I), len(I))
check("raw PR authors populated", sum(bool(r["userid"]) for r in P), len(P))
check("raw issue dates valid", all(D(r["Created_date"]) is not None for r in I), True)
check("raw PR dates valid", all(D(r["Created_date"]) is not None for r in P), True)
check("V1: total issues", len(mi), 1025); check("V1: total PRs", len(mp), 667)
check("V1: open/closed issues", (sum(r["is_open"] == "True" for r in mi), sum(r["is_open"] == "False" for r in mi)), (44, 981))
check("V1: merged / closed-unmerged / open PRs", tuple(sum(r["Outcome"] == k for r in mp) for k in ("Merged", "Closed without merge", "Open")), (574, 87, 6))
check("V1: distinct contributors (union of issue+PR authors)", len(mc), 260)
check("V1: assigned issues", sum(r["has_assignee"] == "True" for r in mi), 600)
check("V1: commits in punch card", sum(int(r["NumberOfCommits"]) for r in mod("punch_card")), 934)
check("As-of date", str(asof), "2026-07-15")

# 2. first observed + cohort week (independent loop)
first = {}
for r in I + P:
    d = D(r["Created_date"]); u = r["userid"]
    first[u] = min(first.get(u, d), d)
check("first-observed matches for every contributor", all(D(c["FirstObservedDate"]) == first[c["userid"]] for c in mc), True)
check("cohort week is Monday of first observed", all(D(c["CohortWeek"]) == first[c["userid"]] - timedelta(days=first[c["userid"]].weekday()) for c in mc), True)

# 3. 30-day retention (independent)
days = defaultdict(set)
for r in I + P: days[r["userid"]].add(D(r["Created_date"]))
elig = [u for u, f in first.items() if (asof - f).days >= 30]
ret = [u for u in elig if any(1 <= (d - first[u]).days <= 30 for d in days[u])]
check("30d eligible count", sum(c["Eligible30"] == "True" for c in mc), len(elig))
check("30d retained count", sum(c["Retained30"] == "True" for c in mc), len(ret))
check("retained only among eligible", all(c["Eligible30"] == "True" for c in mc if c["Retained30"] == "True"), True)

# 4. new vs returning per week: sum of weekly new contributors == contributors
newby = defaultdict(int)
for u, f in first.items(): newby[f - timedelta(days=f.weekday())] += 1
check("sum of cohort sizes == contributors", sum(newby.values()), 260)
check("activity IsFirstDay distinct users == contributors", len({a["userid"] for a in ma if a["IsFirstDay"] == "True"}), 260)

# 5. first merge (independent)
fm = {}
for r in P:
    if r["Merged_date"]:
        u = r["userid"]; m = D(r["Merged_date"])
        if u not in fm or m < fm[u][0]: fm[u] = (m, D(r["Created_date"]))
check("contributors with merged PR", sum(int(c["PRsMerged"]) > 0 for c in mc), len(fm))
check("days first-observed->first merge", all((D(c["FirstMergedDate"]) - first[c["userid"]]).days == int(c["DaysFirstObservedToFirstMerge"]) for c in mc if c["FirstMergedDate"]), True)
check("first-merge date is the earliest merge", all(D(c["FirstMergedDate"]) == fm[c["userid"]][0] for c in mc if c["FirstMergedDate"]), True)
check("no negative durations", all(int(r["DaysToMerge"]) >= 0 for r in mp if r["DaysToMerge"]) and all(int(r["ResolutionDays"]) >= 0 for r in mi if r["ResolutionDays"]), True)
check("first-PR flag: one per PR author", sum(r["IsAuthorsFirstPR"] == "True" for r in mp), len({r["userid"] for r in P}))

# 6. open-work aging + historical backlog at several dates (independent)
for n in (0, 30, 60):
    dte = asof - timedelta(days=66 - n) if n < 66 else asof
    iss = sum(D(r["Created_date"]) <= dte and not (r["Closed_date"] and D(r["Closed_date"]) <= dte) for r in I)
    chk = sum(D(r["CreatedDate"]) <= dte and not (r["ClosedDate"] and D(r["ClosedDate"]) <= dte) for r in mi)
    check(f"backlog (issues) at {dte}", chk, iss)
check("backlog at as-of == open issues", sum(D(r["Created_date"]) <= asof and not (r["Closed_date"] and D(r["Closed_date"]) <= asof) for r in I), 44)
check("aging only on open items", all((r["AgeBucket"] != "") == (r["is_open"] == "True") for r in mi), True)
check("open issue ages", sorted(int(float(r["AgeDaysAtAsOf"])) for r in mi if r["AgeDaysAtAsOf"])[-1], (asof - min(D(r["Created_date"]) for r in I if r["state"] == "open")).days)

# 7. sequences: re-derive with different algorithm (set of "start" dates)
def seq(ds):
    ds = sorted(ds); starts = [i for i, d in enumerate(ds) if i == 0 or (d - ds[i - 1]).days > 3]
    ends = starts[1:] + [len(ds)]; return [(e - s) for s, e in zip(starts, ends)]
check("sequence counts & longest", all((len(seq(days[c["userid"]])), max(seq(days[c["userid"]]))) == (int(c["SequenceCount"]), int(c["LongestSeqActiveDays"])) for c in mc), True)

# 8. honesty checks for date-only data: no hour-level values, no fake timestamps
check("no hour columns populated (precision Day)", any(r["ResolutionHours"] for r in mi) or any(r["HoursToMerge"] for r in mp) or any(r["FirstMergedPRHours"] for r in mc), False)
check("no datetime values invented", any(r["created_at"] for r in mi) or any(r["merged_at"] for r in mp), False)
check("precision flag", (meta["TimestampPrecision"], meta["HasHourPrecision"]), ("Day", "False"))
check("weekly activity week offsets >= 0", all(int(a["WeeksSinceCohort"]) >= 0 for a in ma), True)

# 9. cohort grid vs independent computation
grid = mod("cohort_grid")
wk = lambda d: d - timedelta(days=d.weekday())
exp = defaultdict(set)
for r in I + P:
    u = r["userid"]; exp[(wk(first[u]), (wk(D(r["Created_date"])) - wk(first[u])).days // 7)].add(u)
check("grid active counts", all(len(exp.get((D(g["CohortWeek"]), int(g["WeeksSinceCohort"])), ())) == int(g["ActiveContributors"]) for g in grid), True)
check("grid week-0 active == cohort size", all(int(g["ActiveContributors"]) == int(g["CohortSize"]) for g in grid if g["WeeksSinceCohort"] == "0"), True)
check("grid: unobserved only for incomplete weeks", all((D(g["CohortWeek"]) + timedelta(days=7*int(g["WeeksSinceCohort"]) + 6) <= asof) == (g["IsObserved"] == "True") for g in grid), True)
check("grid cohort sizes sum", sum(int(g["CohortSize"]) for g in grid if g["WeeksSinceCohort"] == "0"), 260)

w = max(len(c[0]) for c in checks)
for n, g, e, ok in checks: print(("PASS " if ok else "FAIL ") + n.ljust(w), "" if ok else f" got={g} expected={e}")
print(f"\n{len(checks)-len(fails)}/{len(checks)} checks passed"); sys.exit(1 if fails else 0)
