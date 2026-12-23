#!/usr/bin/env python3
"""Collect Hacker News voice-of-customer data with retries (Algolia API, public, no auth).

Usage:
  hn_voc.py search <out.json> <query>...   top stories per query
  hn_voc.py thread <out_dir> <story_id>...  full comment tree, saved as hn_<id>.json, top levels printed

Requests carry only a generic User-Agent; never put the user's identity in queries.
"""
import html
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "peerscope-voc/0.1"}
API = "https://hn.algolia.com/api/v1"


def item_url(item_id):
    # Print citable links, not bare ids: reports copied bare ids and readers could not open them (2026-10-07 eval).
    return f"https://news.ycombinator.com/item?id={item_id}"


def get(url, attempts=3, base_delay=2.0):
    for i in range(attempts):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except Exception:
            if i == attempts - 1:
                raise
            time.sleep(base_delay * (i + 1))


def flatten(node, depth=0):
    for c in node.get("children") or []:
        text = html.unescape(re.sub(r"<[^>]+>", " ", c.get("text") or "")).strip()
        if text:
            yield c["id"], depth, c.get("author"), re.sub(r"\s+", " ", text)
        yield from flatten(c, depth + 1)


def main(argv):
    if len(argv) < 3 or argv[0] not in ("search", "thread"):
        print(__doc__)
        return 2
    mode, dest, items = argv[0], pathlib.Path(argv[1]).expanduser(), argv[2:]
    if mode == "search":
        out = {}
        for q in items:
            hits = get(f"{API}/search?" + urllib.parse.urlencode({"query": q, "tags": "story", "hitsPerPage": 10}))["hits"]
            out[q] = [{k: h.get(k) for k in ("objectID", "title", "url", "points", "num_comments", "created_at")} for h in hits]
            for h in out[q]:
                points = "N/A" if h["points"] is None else h["points"]
                comments = "N/A" if h["num_comments"] is None else h["num_comments"]
                print(f'{q[:20]:20} {points:>4} {comments:>4} {(h["created_at"] or "")[:10]} {item_url(h["objectID"])} {(h["title"] or "")[:70]}')
        dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0
    dest.mkdir(parents=True, exist_ok=True)
    for sid in items:
        d = get(f"{API}/items/{sid}")
        (dest / f"hn_{sid}.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        rows = []
        count = 0
        for cid, depth, author, text in flatten(d):
            count += 1
            if depth <= 1:
                rows.append((cid, depth, author, text[:220]))
        print(f"## {item_url(sid)} {d.get('title')} ({count} comments)")
        for cid, depth, author, text in rows:
            print(f"{item_url(cid)} d{depth} {author}: {text}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
