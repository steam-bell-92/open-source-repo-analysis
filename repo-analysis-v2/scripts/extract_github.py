#!/usr/bin/env python3
"""Timestamp-recovery extractor for open-source-repo-analysis V2.

Pulls issues, pull requests and commits from the GitHub REST API and writes CSVs
with full ISO-8601 UTC timestamps (V1 truncated everything to a date).

Authentication (optional but recommended; unauthenticated limit is 60 requests/hour):
    export GITHUB_TOKEN=...        # or GH_TOKEN. Fine-grained token, public-repo read-only is enough.
The token is read from the environment only. It is never printed, logged or written to disk.

Usage:
    python scripts/extract_github.py                       # issues, PRs, commits
    python scripts/extract_github.py --max-pages 1         # smoke test
    python scripts/extract_github.py --pr-details          # + per-PR detail (1 request per PR)
Output: data/live/{issues,pull_requests,commits}.csv and data/live/extraction_meta.json
Existing files are only replaced after a complete, successful run (atomic rename).
"""
import argparse, csv, json, os, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone

API = "https://api.github.com"
OWNER_DEFAULT, REPO_DEFAULT = "steam-bell-92", "python-mini-project"


class RateLimited(Exception):
    pass


def request(url, token):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "repo-analysis-v2",
               "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, headers=headers)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                remaining = int(r.headers.get("X-RateLimit-Remaining", "1"))
                return json.load(r), remaining, r.headers.get("Link", "")
        except urllib.error.HTTPError as e:
            if e.code in (403, 429) and e.headers.get("X-RateLimit-Remaining") == "0":
                reset = int(e.headers.get("X-RateLimit-Reset", "0"))
                raise RateLimited(f"Rate limit exhausted; resets at {datetime.fromtimestamp(reset, timezone.utc).isoformat()}")
            if e.code in (500, 502, 503, 504) and attempt < 2:
                time.sleep(2 ** attempt); continue
            raise RuntimeError(f"HTTP {e.code} for {url.split('?')[0]}")
    raise RuntimeError("unreachable")


def paged(path, token, params, max_pages):
    page, out = 1, []
    while True:
        q = "&".join(f"{k}={v}" for k, v in {**params, "per_page": 100, "page": page}.items())
        data, remaining, link = request(f"{API}{path}?{q}", token)
        out.extend(data)
        print(f"  {path} page {page}: {len(data)} rows (rate-limit remaining: {remaining})", file=sys.stderr)
        if 'rel="next"' not in link or (max_pages and page >= max_pages):
            return out
        if remaining <= 1:
            raise RateLimited("Rate limit nearly exhausted; configure GITHUB_TOKEN and re-run")
        page += 1


def user_fields(u):
    u = u or {}
    return {"user": u.get("login"), "userid": u.get("id"), "user_type": u.get("type")}


def parse_issue(j):
    a = j.get("assignee") or {}
    return {"number": j["number"], "title": j.get("title"), **user_fields(j.get("user")),
            "state": j.get("state"), "state_reason": j.get("state_reason"), "locked": j.get("locked"),
            "assignee": a.get("login"), "assignee_id": a.get("id"), "comments": j.get("comments"),
            "labels": ";".join(l["name"] for l in j.get("labels", [])),
            "created_at": j.get("created_at"), "updated_at": j.get("updated_at"), "closed_at": j.get("closed_at")}


def parse_pr(j):
    a = (j.get("assignee") or {})
    row = {"number": j["number"], "title": j.get("title"), **user_fields(j.get("user")),
           "state": j.get("state"), "draft": j.get("draft"), "locked": j.get("locked"),
           "assignee": a.get("login"), "assignee_id": a.get("id"),
           "created_at": j.get("created_at"), "updated_at": j.get("updated_at"),
           "closed_at": j.get("closed_at"), "merged_at": j.get("merged_at"),
           "author_association": j.get("author_association")}
    return row


def parse_commit(j):
    c, a = j.get("commit", {}), j.get("author") or {}
    return {"sha": j["sha"], "author": a.get("login"), "author_id": a.get("id"), "author_type": a.get("type"),
            "git_author_name": c.get("author", {}).get("name"),
            "authored_at": c.get("author", {}).get("date"), "committed_at": c.get("committer", {}).get("date")}


def write_csv(path, rows):
    if not rows:
        raise RuntimeError(f"No rows for {path}; refusing to overwrite")
    tmp = path + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    return tmp


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--owner", default=OWNER_DEFAULT); ap.add_argument("--repo", default=REPO_DEFAULT)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "data", "live"))
    ap.add_argument("--max-pages", type=int, default=0, help="limit pages per endpoint (0 = all)")
    ap.add_argument("--pr-details", action="store_true", help="fetch per-PR detail (merged_by, commits, additions...)")
    args = ap.parse_args()
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    print("Authenticated: " + ("yes" if token else "NO (60 requests/hour limit)"), file=sys.stderr)
    base = f"/repos/{args.owner}/{args.repo}"
    try:
        raw_issues = paged(f"{base}/issues", token, {"state": "all", "sort": "created", "direction": "asc"}, args.max_pages)
        issues = [parse_issue(j) for j in raw_issues if "pull_request" not in j]
        raw_prs = paged(f"{base}/pulls", token, {"state": "all", "sort": "created", "direction": "asc"}, args.max_pages)
        prs = [parse_pr(j) for j in raw_prs]
        if args.pr_details:
            for r in prs:
                d, rem, _ = request(f"{API}{base}/pulls/{r['number']}", token)
                mb = d.get("merged_by") or {}
                r.update(merged_by=mb.get("login"), commits=d.get("commits"), additions=d.get("additions"),
                         deletions=d.get("deletions"), changed_files=d.get("changed_files"),
                         review_comments=d.get("review_comments"))
                if rem <= 1:
                    raise RateLimited("Rate limit nearly exhausted during --pr-details")
        commits = [parse_commit(j) for j in paged(f"{base}/commits", token, {}, args.max_pages)]
    except RateLimited as e:
        print(f"STOPPED (nothing written, existing files untouched): {e}", file=sys.stderr); sys.exit(2)
    except RuntimeError as e:
        print(f"FAILED (nothing written): {e}", file=sys.stderr); sys.exit(1)

    os.makedirs(args.out, exist_ok=True)
    targets = {"issues.csv": issues, "pull_requests.csv": prs, "commits.csv": commits}
    tmps = {name: write_csv(os.path.join(args.out, name), rows) for name, rows in targets.items()}
    meta = {"extracted_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "repo": f"{args.owner}/{args.repo}", "authenticated": bool(token),
            "partial": bool(args.max_pages), "rows": {k: len(v) for k, v in targets.items()},
            "timestamp_precision": "second (UTC, ISO 8601)"}
    for name, tmp in tmps.items():
        os.replace(tmp, os.path.join(args.out, name))
    with open(os.path.join(args.out, "extraction_meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print(json.dumps(meta), file=sys.stderr)


if __name__ == "__main__":
    main()
