#!/usr/bin/env python3
"""Summarize peerscope performance raw files into a Markdown table.

Usage: bench_summary.py <eval/perf/raw dir> [--baseline <product>]

Each raw JSON: {product, version, scenario, load, concurrency, round, samples_ms:[...], errors, rss_mb?, cpu_pct?}
Groups by (scenario, load, concurrency, product); pools samples across rounds;
reports p50/p95/p99, round-to-round CV of p50, error rate, max RSS, and ratio vs baseline p50.
"""
import argparse
import json
import pathlib
import statistics
import sys
from collections import defaultdict


def pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("--baseline", help="product used as 1.0x reference (default: first product seen)")
    a = ap.parse_args()

    groups = defaultdict(lambda: {"samples": [], "round_p50": [], "errors": 0, "rss": [], "version": set()})
    products = []
    for f in sorted(pathlib.Path(a.raw).rglob("*.json")):
        d = json.loads(f.read_text())
        key = (d["scenario"], str(d["load"]), int(d["concurrency"]), d["product"])
        g = groups[key]
        s = d.get("samples_ms", [])
        g["samples"] += s
        if s:
            g["round_p50"].append(pct(s, 0.5))
        g["errors"] += int(d.get("errors", 0))
        if d.get("rss_mb") is not None:
            g["rss"].append(float(d["rss_mb"]))
        g["version"].add(str(d.get("version", "?")))
        if d["product"] not in products:
            products.append(d["product"])
    if not groups:
        print("no raw files found", file=sys.stderr)
        return 1
    base = a.baseline or products[0]

    print(f"| scenario | load | conc | product | version | n | p50 ms | p95 ms | p99 ms | CV(p50) | err% | RSS MB | p50 vs {base} |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for key in sorted(groups):
        sc, load, conc, prod = key
        g = groups[key]
        n = len(g["samples"])
        p50 = pct(g["samples"], 0.5)
        cv = (statistics.pstdev(g["round_p50"]) / statistics.mean(g["round_p50"])) if len(g["round_p50"]) > 1 and statistics.mean(g["round_p50"]) else float("nan")
        errp = 100 * g["errors"] / (n + g["errors"]) if n + g["errors"] else 0
        bg = groups.get((sc, load, conc, base))
        ratio = p50 / pct(bg["samples"], 0.5) if bg and bg["samples"] else float("nan")
        flag = " ⚠不稳定" if cv == cv and cv > 0.10 else ""
        rss = f"{max(g['rss']):.0f}" if g["rss"] else "-"
        print(f"| {sc} | {load} | {conc} | {prod} | {','.join(sorted(g['version']))} | {n} | {p50:.2f} | {pct(g['samples'],0.95):.2f} | {pct(g['samples'],0.99):.2f} | {cv:.1%}{flag} | {errp:.1f} | {rss} | {ratio:.2f}x |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
