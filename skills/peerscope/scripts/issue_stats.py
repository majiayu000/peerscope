#!/usr/bin/env python3
"""GitHub issue health for one repo via the `gh` CLI.

Usage: issue_stats.py <owner/repo> [--days 180] [--limit 1000]

Prints JSON: open/closed counts, median first-response hours from another identified account (sampled),
median time-to-close days, stale share (open & no update in 90d),
bug/feature label share, and top-reacted open issues (pain candidates).
The truncated flag signals possible omissions when either the requested limit or
GitHub search's 1,000-result cap is reached; it does not measure the exact total.
"""
import argparse
import datetime as dt
import json
import statistics
import subprocess
import sys


# The source uses GitHub issue search; a single query exposes at most 1,000 rows.
SEARCH_RESULT_CAP = 1000
# gh issue list requests comments(first: 100) without paging that connection.
LIST_COMMENT_CAP = 100


def gh(args):
    out = subprocess.run(["gh", *args], capture_output=True)
    if out.returncode != 0:
        raise SystemExit(out.stderr.decode("utf-8", errors="replace").strip() or f"gh {' '.join(args)} failed")
    return json.loads(out.stdout or "null")


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("--days", type=int, default=180)
    ap.add_argument("--limit", type=int, default=1000)
    ap.add_argument("--sample-comments", type=int, default=30)
    a = ap.parse_args()
    for flag, value, minimum in (("--days", a.days, 1), ("--limit", a.limit, 1),
                                 ("--sample-comments", a.sample_comments, 0)):
        if value < minimum:
            ap.error(f"argument {flag}: must be at least {minimum}")

    now = dt.datetime.now(dt.timezone.utc)
    since = (now - dt.timedelta(days=a.days)).date().isoformat()
    fields = "number,title,author,state,createdAt,closedAt,updatedAt,labels,reactionGroups,url"
    if a.sample_comments:
        fields += ",comments"
    source_limit = min(a.limit, SEARCH_RESULT_CAP)
    issues = gh(["issue", "list", "-R", a.repo, "--state", "all", "--limit", str(source_limit),
                 "--search", f"created:>={since}", "--json", fields])

    closed = [i for i in issues if i["state"] == "CLOSED" and i.get("closedAt")]
    open_ = [i for i in issues if i["state"] == "OPEN"]
    ttc = [(ts(i["closedAt"]) - ts(i["createdAt"])).total_seconds() / 86400 for i in closed]
    stale = [i for i in open_ if (now - ts(i["updatedAt"])).days >= 90]

    def has(i, words):
        names = " ".join(l["name"].lower() for l in i.get("labels", []))
        return any(w in names for w in words)

    first_resp = []
    for i in issues[: a.sample_comments]:
        opener = (i.get("author") or {}).get("login")
        if not opener:
            continue
        comments = i.get("comments") or []
        # The list export does not report whether another comment page exists.
        # Only saturated, sampled issues need the paginated issue-view export.
        if len(comments) >= LIST_COMMENT_CAP:
            comments = gh(["issue", "view", str(i["number"]), "-R", a.repo,
                           "--json", "comments"])["comments"] or []
        first_reply = min((stamp for c in comments
                   if (actor := (c.get("author") or {}).get("login"))
                   and actor.casefold() != opener.casefold()
                   and (stamp := ts(c.get("createdAt"))) is not None), default=None)
        if first_reply is not None:
            first_resp.append((first_reply - ts(i["createdAt"])).total_seconds() / 3600)

    def reactions(i):
        return sum(g.get("users", {}).get("totalCount", 0) for g in i.get("reactionGroups") or [])

    top = sorted(open_, key=reactions, reverse=True)[:10]
    result = {
        "repo": a.repo,
        "window_days": a.days,
        "fetched": len(issues),
        # Conservative cap signal: equality cannot prove another match exists.
        "truncated": len(issues) >= source_limit,
        "open": len(open_),
        "closed": len(closed),
        "median_days_to_close": round(statistics.median(ttc), 1) if ttc else None,
        "median_hours_first_response_sampled": round(statistics.median(first_resp), 1) if first_resp else None,
        "first_response_sample_size": len(first_resp),
        "stale_open_share": round(len(stale) / len(open_), 3) if open_ else None,
        "bug_share": round(sum(has(i, ["bug"]) for i in issues) / len(issues), 3) if issues else None,
        "feature_share": round(sum(has(i, ["feature", "enhancement"]) for i in issues) / len(issues), 3) if issues else None,
        "top_reacted_open": [{"n": i["number"], "title": i["title"], "reactions": reactions(i), "url": i["url"]} for i in top],
        "collected_at": now.isoformat(timespec="seconds"),
        "evidence_level": "E3",
    }
    try:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except UnicodeEncodeError:
        # JSON escapes preserve every code point even on narrow output streams.
        print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
