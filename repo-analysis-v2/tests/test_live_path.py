"""Exercises the LIVE (timestamp) code path with a SYNTHETIC fixture. The fixture is generated here purely to test code;
it is never written to data/ and its timestamps are NOT real. Run: python tests/test_live_path.py"""
import csv, json, os, sys, tempfile, subprocess
from datetime import datetime, timedelta
R = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
tmp = tempfile.mkdtemp(); live = os.path.join(tmp, "live"); out = os.path.join(tmp, "out"); os.makedirs(live)
def w(name, rows):
    with open(f"{live}/{name}", "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
t0 = datetime(2026, 6, 1, 9, 0, 0); iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
w("issues.csv", [dict(number=1, title="a", user="alice", userid=1, user_type="User", state="closed", state_reason="completed", locked="False", assignee="bob", assignee_id=2, comments=0, labels="", created_at=iso(t0), updated_at=iso(t0), closed_at=iso(t0 + timedelta(hours=30))),
                 dict(number=3, title="c", user="ci[bot]", userid=9, user_type="Bot", state="open", state_reason="", locked="False", assignee="", assignee_id="", comments=0, labels="", created_at=iso(t0 + timedelta(days=2)), updated_at=iso(t0 + timedelta(days=2)), closed_at="")])
w("pull_requests.csv", [dict(number=2, title="b", user="bob", userid=2, user_type="User", state="closed", draft="False", locked="False", assignee="", assignee_id="", created_at=iso(t0 + timedelta(hours=1)), updated_at=iso(t0 + timedelta(hours=5)), closed_at=iso(t0 + timedelta(hours=5, minutes=30)), merged_at=iso(t0 + timedelta(hours=5, minutes=30)), author_association="MEMBER")])
json.dump({"extracted_at_utc": "2026-06-10T00:00:00+00:00", "partial": False}, open(f"{live}/extraction_meta.json", "w"))
subprocess.run([sys.executable, f"{R}/scripts/build_dataset.py", "--source", "live", "--live-dir", live, "--out-dir", out], check=True, capture_output=True)
rd = lambda n: list(csv.DictReader(open(f"{out}/{n}.csv")))
meta, iss, pr, con = rd("meta")[0], rd("issues"), rd("pull_requests"), {c["user"]: c for c in rd("contributors")}
fails = []
def check(n, g, e):
    print(("PASS " if g == e else "FAIL ") + n + ("" if g == e else f" got={g} expected={e}")); g != e and fails.append(n)
check("precision Second / hours enabled", (meta["TimestampPrecision"], meta["HasHourPrecision"]), ("Second", "True"))
check("as-of uses extraction date", meta["AsOfDate"], "2026-06-10")
check("issue resolution hours (30h)", [r["ResolutionHours"] for r in iss if r["number"] == "1"][0], "30.0")
check("PR hours to merge (4.5h)", pr[0]["HoursToMerge"], "4.5")
check("timestamps preserved to the second", pr[0]["merged_at"], "2026-06-01 14:30:00")
check("bot flagged from user_type", con["ci[bot]"]["IsBot"], "Yes"); check("human flagged No", con["alice"]["IsBot"], "No")
check("first merged PR hours", con["bob"]["FirstMergedPRHours"], "4.5")
check("first activity same-timestamp ties are honest", con["alice"]["FirstActivityType"], "Issue opened")
sys.exit(1 if fails else 0)
