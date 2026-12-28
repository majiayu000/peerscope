#!/usr/bin/env python3
"""Collect Hacker News voice-of-customer data with retries (Algolia API, public, no auth).

Usage:
  hn_voc.py search <out.json> <query>...   top stories per query
  hn_voc.py thread <out_dir> <story_id>...  full comment tree, saved as hn_<id>.json, top levels printed

Requests carry only a generic User-Agent; never put the user's identity in queries.
"""
from html.parser import HTMLParser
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


class CommentText(HTMLParser):
    """Extract visible comment text without leaking quoted HTML attributes."""

    # HN markup uses paragraphs, line breaks and preformatted blocks.
    # Inline links/emphasis and invisible comments do not add whitespace.
    BREAK_TAGS = {"p", "br", "pre", "blockquote", "div", "li", "hr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in self.BREAK_TAGS:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in self.BREAK_TAGS:
            self.parts.append(" ")


def comment_text(markup):
    parser = CommentText()
    parser.feed(markup)
    parser.close()
    return "".join(parser.parts).strip()


def flatten(node, depth=0):
    for c in node.get("children") or []:
        text = comment_text(c.get("text") or "")
        if text:
            yield c["id"], depth, c.get("author"), re.sub(r"\s+", " ", text)
        yield from flatten(c, depth + 1)


def print_preview(line):
    # Keep the console encoding; escape only characters it cannot display.
    try:
        print(line)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or "utf-8"
        print(line.encode(encoding, "backslashreplace").decode(encoding))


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
                print_preview(f'{q[:20]:20} {points:>4} {comments:>4} {(h["created_at"] or "")[:10]} {item_url(h["objectID"])} {(h["title"] or "")[:70]}')
        dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0
    dest.mkdir(parents=True, exist_ok=True)
    for sid in items:
        d = get(f"{API}/items/{sid}")
        # Stream the complete evidence instead of allocating another full
        # serialized copy; keep only the text actually shown in the preview.
        with (dest / f"hn_{sid}.json").open("w", encoding="utf-8") as out:
            json.dump(d, out, ensure_ascii=False)
        count = 0
        preview = []
        for cid, depth, author, text in flatten(d):
            count += 1
            if depth <= 1:
                preview.append((cid, depth, author, text[:220]))
        print_preview(f"## {item_url(sid)} {d.get('title')} ({count} comments)")
        for cid, depth, author, text in preview:
            print_preview(f"{item_url(cid)} d{depth} {author}: {text}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
