#!/usr/bin/env python3
"""Adoption / traction / health numbers from endpoints verified on 2026-10-05.

Usage:
  adoption_stats.py <kind:name> [...] [--snapshot DIR]

kinds: npm pypi crate docker brew cask hf openvsx amo vscode gh scorecard eco ios domain hn
  examples: npm:react  pypi:requests  crate:serde  docker:ollama/ollama  brew:ripgrep
            hf:meta-llama/Llama-3.1-8B-Instruct  gh:ollama/ollama  eco:npmjs.org/react
            ios:6448311069@us  domain:cursor.com  hn:ollama  amo:ublock-origin
            openvsx:esbenp/prettier-vscode  vscode:esbenp.prettier-vscode

Prints JSON Lines: {kind,name,metric,value,window,source_url,fetched_at,caveat}.
With --snapshot DIR, appends to DIR/<kind>_<name>.jsonl and also emits
`<metric>_delta` / `<metric>_per_day` rows versus the previous snapshot.
Derived rows retain the measured window in source_window; window describes the comparison interval.
A failing source or one that returns no measurements emits one
{"metric":"error",...} row and the run continues; no data is distinct from a measured zero.
"""
import argparse
import datetime as dt
import json
import math
import pathlib
import subprocess
import sys
import time
import urllib.parse
import urllib.request

UA = "peerscope-adoption/0.1 (+https://github.com)"
_last_host: dict = {}


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def retry(fn, attempts: int = 3, base_delay: float = 1.5):
    """Call fn(), retrying transient failures (timeouts, EOF, 5xx) with backoff."""
    last = None
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 - network errors come in many types
            last = e
            if i + 1 < attempts:
                time.sleep(base_delay * (2 ** i))
    raise last


def fetch(url: str, data: bytes | None = None, headers: dict | None = None):
    return retry(lambda: _fetch(url, data, headers))


def _fetch(url: str, data: bytes | None = None, headers: dict | None = None):
    host = urllib.parse.urlsplit(url).netloc
    wait = 1.0 - (time.time() - _last_host.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        _last_host[host] = time.time()
        return json.loads(r.read().decode())


def gh(path: str, *extra):
    def once():
        out = subprocess.run(["gh", "api", path, *extra], capture_output=True, text=True)
        if out.returncode != 0:
            raise RuntimeError(out.stderr.strip()[:200])
        return json.loads(out.stdout or "null")
    return retry(once)


def row(kind, name, metric, value, window, url, caveat=""):
    return {"kind": kind, "name": name, "metric": metric, "value": value, "window": window,
            "source_url": url, "fetched_at": now_iso(), "caveat": caveat}


def q(s: str) -> str:
    return urllib.parse.quote(s, safe="@/")


def k_npm(n):
    rows = []
    for w in ("last-week", "last-month"):
        u = f"https://api.npmjs.org/downloads/point/{w}/{q(n)}"
        rows.append(row("npm", n, "downloads", fetch(u)["downloads"], w, u, "includes CI/mirrors/transitive installs"))
    return rows


def k_pypi(n):
    u = f"https://pypistats.org/api/packages/{q(n)}/recent"
    d = fetch(u)["data"]
    return [row("pypi", n, "downloads", d[k], k, u, "pypistats; includes mirrors") for k in ("last_day", "last_week", "last_month")]


def k_crate(n):
    u = f"https://crates.io/api/v1/crates/{q(n)}"
    c = fetch(u)["crate"]
    return [row("crate", n, "downloads", c["downloads"], "all-time", u),
            row("crate", n, "downloads", c.get("recent_downloads"), "90d", u)]


def k_docker(n):
    ns, repo = n.split("/", 1) if "/" in n else ("library", n)
    u = f"https://hub.docker.com/v2/repositories/{ns}/{repo}/"
    d = fetch(u)
    return [row("docker", n, "pull_count", d["pull_count"], "all-time", u, "cumulative; CI/auto-update inflate"),
            row("docker", n, "last_updated", d.get("last_updated"), "-", u)]


def _brew(kind, n, path):
    u = f"https://formulae.brew.sh/api/{path}/{q(n)}.json"
    a = fetch(u).get("analytics", {})
    rows = []
    for key, val in a.items():
        for win, counts in val.items():
            rows.append(row(kind, n, key, sum(counts.values()) if isinstance(counts, dict) else counts, win, u,
                            "only users with analytics on; install_on_request excludes dependency installs"))
    return rows


def k_brew(n):
    return _brew("brew", n, "formula")


def k_cask(n):
    return _brew("cask", n, "cask")


def k_hf(n):
    u = f"https://huggingface.co/api/models/{n}?expand[]=downloads&expand[]=likes&expand[]=downloadsAllTime"
    d = fetch(u)
    return [row("hf", n, "downloads", d.get("downloads"), "30d", u, "quantized/mirror repos split the family"),
            row("hf", n, "downloads", d.get("downloadsAllTime"), "all-time", u),
            row("hf", n, "likes", d.get("likes"), "all-time", u)]


def k_openvsx(n):
    ns, ext = n.split("/", 1) if "/" in n else n.split(".", 1)
    u = f"https://open-vsx.org/api/{ns}/{ext}"
    d = fetch(u)
    return [row("openvsx", n, "downloads", d.get("downloadCount"), "all-time", u),
            row("openvsx", n, "rating", d.get("averageRating"), "-", u)]


def k_amo(n):
    u = f"https://addons.mozilla.org/api/v5/addons/addon/{q(n)}/"
    d = fetch(u)
    return [row("amo", n, "average_daily_users", d.get("average_daily_users"), "daily", u, "cleanest extension DAU"),
            row("amo", n, "weekly_downloads", d.get("weekly_downloads"), "week", u),
            row("amo", n, "rating_count", d.get("ratings", {}).get("count"), "all-time", u)]


def k_vscode(n):
    u = "https://marketplace.visualstudio.com/_apis/public/gallery/extensionquery"
    body = json.dumps({"filters": [{"criteria": [{"filterType": 7, "value": n}]}], "flags": 914}).encode()
    d = fetch(u, data=body, headers={"Content-Type": "application/json", "Accept": "application/json;api-version=3.0-preview.1"})
    exts = d["results"][0]["extensions"]
    if not exts:
        raise RuntimeError("extension not found")
    stats = {s["statisticName"]: s["value"] for s in exts[0].get("statistics", [])}
    return [row("vscode", n, k, stats.get(k), "all-time", u, "non-public API; install is cumulative")
            for k in ("install", "averagerating", "ratingcount") if k in stats]


def k_gh(n):
    o, r = n.split("/", 1)
    base = f"https://github.com/{n}"
    d = gh(f"repos/{n}")
    rows = [row("gh", n, "stars", d["stargazers_count"], "all-time", base),
            row("gh", n, "forks", d["forks_count"], "all-time", base),
            row("gh", n, "pushed_at", d["pushed_at"], "-", base)]
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
    gq = ('query($o:String!,$r:String!,$s:GitTimestamp!){repository(owner:$o,name:$r){'
          'issues(states:OPEN){totalCount} pullRequests(states:OPEN){totalCount} releases{totalCount} '
          'defaultBranchRef{target{... on Commit{history(since:$s){totalCount}}}}}}')
    g = gh("graphql", "-f", f"query={gq}", "-F", f"o={o}", "-F", f"r={r}", "-F", f"s={since}")["data"]["repository"]
    branch = g["defaultBranchRef"]
    target = branch["target"] if branch else None
    history = target.get("history") if target else None
    rows += [row("gh", n, "open_issues", g["issues"]["totalCount"], "now", base),
             row("gh", n, "open_prs", g["pullRequests"]["totalCount"], "now", base),
             row("gh", n, "commits", history["totalCount"] if history is not None else None, "90d", base, "default branch only")]
    contrib = gh(f"repos/{n}/contributors?per_page=100")
    counts = sorted((c.get("contributions", 0) for c in (contrib or [])), reverse=True)
    total, acc, bus = sum(counts), 0, 0
    for c in counts:
        acc += c
        bus += 1
        if acc >= total / 2:
            break
    rows.append(row("gh", n, "bus_factor_50", bus if contrib is not None else None, "top-100 contributors", base, "commit-count based"))
    rel = gh(f"repos/{n}/releases?per_page=10")
    stable = [x for x in rel if not x.get("prerelease") and not x.get("draft")]
    if stable:
        rows.append(row("gh", n, "latest_release_asset_downloads", sum(a["download_count"] for a in stable[0]["assets"]),
                        stable[0]["tag_name"], stable[0]["html_url"], "closest public install proxy for binaries"))
    return rows


def k_scorecard(n):
    u = f"https://api.securityscorecards.dev/projects/github.com/{n}"
    d = fetch(u)
    checks = {c["name"]: c["score"] for c in d.get("checks", [])}
    return [row("scorecard", n, "score", d.get("score"), d.get("date", ""), u),
            row("scorecard", n, "maintained", checks.get("Maintained"), d.get("date", ""), u)]


def k_eco(n):
    reg, pkg = n.split("/", 1)
    u = f"https://packages.ecosyste.ms/api/v1/registries/{reg}/packages/{q(pkg)}"
    d = fetch(u)
    return [row("eco", n, "dependent_packages", d.get("dependent_packages_count"), "now", u, "cross-ecosystem comparable"),
            row("eco", n, "dependent_repos", d.get("dependent_repos_count"), "now", u),
            row("eco", n, "downloads", d.get("downloads"), d.get("downloads_period") or "?", u)]


def k_ios(n):
    app, _, cc = n.partition("@")
    u = f"https://itunes.apple.com/lookup?id={app}&country={cc or 'us'}"
    res = fetch(u)["results"]
    if not res:
        raise RuntimeError("app not found")
    a = res[0]
    return [row("ios", n, "rating_count", a.get("userRatingCount"), "all-time", u, "per-country; scale proxy, not downloads"),
            row("ios", n, "rating", a.get("averageUserRating"), "all-time", u),
            row("ios", n, "last_release", a.get("currentVersionReleaseDate"), "-", u)]


def k_domain(n):
    u = f"https://tranco-list.eu/api/ranks/domain/{n}"
    ranks = fetch(u).get("ranks", [])
    rows = []
    if ranks:
        rows.append(row("domain", n, "tranco_rank", ranks[0]["rank"], ranks[0]["date"], u, "lower is better; relative proxy"))
        if len(ranks) > 29:
            rows.append(row("domain", n, "tranco_rank", ranks[29]["rank"], ranks[29]["date"], u))
    return rows


def k_hn(n):
    u = f"https://hn.algolia.com/api/v1/search?query={urllib.parse.quote(n)}&tags=story&numericFilters=points%3E100&hitsPerPage=1"
    return [row("hn", n, "stories_over_100pts", fetch(u)["nbHits"], "all-time", u)]


KINDS = {k[2:]: f for k, f in globals().items() if k.startswith("k_") and callable(f)}


def previous_snapshot(path: pathlib.Path, kind: str, name: str) -> list:
    """Different targets can share a filename after '/' and '@' are flattened."""
    previous = []
    if path.exists():
        with path.open(encoding="utf-8") as history:
            for number, line in enumerate(history, 1):
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                    if not isinstance(r, dict) or not all(
                        isinstance(r.get(key), str) for key in ("kind", "name")
                    ):
                        raise ValueError("missing target identity")
                    if (r["kind"], r["name"]) != (kind, name):
                        continue
                    if not all(isinstance(r.get(key), str) for key in (
                        "metric", "window", "fetched_at"
                    )) or "value" not in r:
                        raise ValueError("missing or invalid measurement fields")
                    stamp = dt.datetime.fromisoformat(r["fetched_at"])
                    if stamp.utcoffset() is None:
                        raise ValueError("timestamp must include a timezone")
                except ValueError as exc:
                    raise ValueError(f"invalid snapshot record at line {number}: {exc}") from exc
                if previous and r["fetched_at"] != previous[-1]["fetched_at"]:
                    previous.clear()
                previous.append(r)
    return previous


def snapshot_deltas(prev: list, cur: list) -> list:
    """Compare numeric rows by (metric, window); emit delta and per-day rate."""
    idx = {(r["metric"], r["window"]): r for r in prev}
    out = []
    for r in cur:
        p = idx.get((r["metric"], r["window"]))
        # bool is an int subclass, but a source flag is not a measurement.
        if not p or any(type(v) not in (int, float) or
                        isinstance(v, float) and not math.isfinite(v)
                        for v in (r["value"], p["value"])):
            continue
        days = (dt.datetime.fromisoformat(r["fetched_at"]) - dt.datetime.fromisoformat(p["fetched_at"])).total_seconds() / 86400
        delta = r["value"] - p["value"]
        comparison = dict(r, source_window=r["window"], window=f"since {p['fetched_at']}")
        out.append(dict(comparison, metric=f"{r['metric']}_delta", value=delta))
        if days > 0.5:
            out.append(dict(comparison, metric=f"{r['metric']}_per_day", value=round(delta / days, 2)))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="+")
    ap.add_argument("--snapshot")
    a = ap.parse_args()
    failed = 0
    for t in a.targets:
        kind, _, name = t.partition(":")
        if kind not in KINDS or not name:
            print(json.dumps(row(kind, name, "error", f"unknown target {t}; kinds: {' '.join(sorted(KINDS))}", "-", "")))
            failed += 1
            continue
        try:
            rows = KINDS[kind](name)
            # Adapters can emit one placeholder per requested metric.
            # Preserve partial observations (including zero), but do not let an
            # entirely unobserved response become the newest snapshot.
            if not any(r["value"] is not None for r in rows):
                raise ValueError("source returned no measurements")
        except Exception as e:  # report and continue with other targets
            rows = [row(kind, name, "error", f"{type(e).__name__}: {e}", "-", "")]
            failed += 1
        stamp = now_iso()  # one timestamp per target so snapshots group cleanly
        for r in rows:
            r["fetched_at"] = stamp
        if a.snapshot and rows and rows[0]["metric"] != "error":
            d = pathlib.Path(a.snapshot)
            f = d / f"{kind}_{name.replace('/', '__').replace('@', '_at_')}.jsonl"
            try:
                d.mkdir(parents=True, exist_ok=True)
                prev = previous_snapshot(f, kind, name)
                # Validate the comparison before touching the existing history.
                derived = snapshot_deltas(prev, rows)
                with f.open("a+b") as fh:
                    # A complete final JSON record need not have a trailing newline.
                    if fh.seek(0, 2):
                        fh.seek(-1, 2)
                        if fh.read(1) != b"\n":
                            fh.write(b"\n")
                    for r in rows:
                        fh.write((json.dumps(r, ensure_ascii=False) + "\n").encode("utf-8"))
                rows += derived
            except (OSError, ValueError, OverflowError) as exc:
                # Never discard a damaged history or suppress independent targets.
                rows = [row(kind, name, "error", f"{f}: {exc}", "-", "")]
                failed += 1
        for r in rows:
            try:
                print(json.dumps(r, ensure_ascii=False))
            except UnicodeEncodeError:
                # Preserve valid JSONL and continue on narrow terminal streams.
                print(json.dumps(r))
    return 1 if failed == len(a.targets) else 0


if __name__ == "__main__":
    sys.exit(main())
