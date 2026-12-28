#!/usr/bin/env python3
"""Summarize peerscope performance raw files into a Markdown table.

Usage: bench_summary.py <eval/perf/raw dir> [--baseline <product>]

Each raw JSON: {product, version, scenario, load, concurrency, round, samples_ms:[...], errors, rss_mb?, cpu_pct?}
Load must be a nonblank label or a finite number. String labels are matched literally;
numbers are compared by their decimal value, independently of their JSON spelling.
Groups by (scenario, load, concurrency, product); pools samples across rounds;
reports p50/p95/p99, round-to-round CV of p50, error rate, max RSS, and ratio vs baseline p50.
A dash denotes an unavailable measure; measured zero values remain numeric.
"""
import argparse
import json
import math
import os
import pathlib
import re
import statistics
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation


def pct(xs, q):
    return _pct_sorted(sorted(xs), q)


def _pct_sorted(xs, q):
    """Interpolate the requested percentile from already sorted samples."""
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def valid_measurement(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value) and value >= 0
    except OverflowError:
        return False


def table_label(value):
    """Keep labels in a single Markdown table cell."""
    value = value.replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    return re.sub(r"(\\*)\|", lambda m: m[1] * 2 + r"\|", value)


class DuplicateKeyError(ValueError):
    pass


_LITERAL_LOAD = re.compile(r'"load"\s*:\s*(-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)')


def numeric_load(source, value):
    """Read only the load as an exact decimal; samples keep their usual float path."""
    if isinstance(value, int):
        return Decimal(value)
    # This is already validated JSON with a numeric top-level load. A single
    # literal key is unambiguous unless the spelling of l/o/a/d was escaped.
    if source.count('"load"') == 1 and "\\u006" not in source:
        match = _LITERAL_LOAD.search(source)
        if match:
            return Decimal(match[1])
    # The key can be escaped or occur inside a nested object. Let the JSON
    # parser resolve those cases instead of taking the wrong numeric token.
    return json.loads(source, parse_float=Decimal)["load"]


def unique_object(pairs):
    """Reject ambiguous raw measurements instead of retaining the last value."""
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise DuplicateKeyError(f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def raw_json_files(raw):
    # rglob suppresses directory scan failures, which can silently remove runs.
    def fail(exc):
        raise exc

    for directory, _, names in os.walk(raw, onerror=fail):
        for name in names:
            path = pathlib.Path(directory, name)
            if path.match("*.json"):
                yield path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("--baseline", help="product used as 1.0x reference (default: first product seen)")
    a = ap.parse_args()

    raw = pathlib.Path(a.raw)
    if not raw.is_dir():
        print(f"{a.raw}: expected a benchmark raw directory", file=sys.stderr)
        return 1

    groups = defaultdict(lambda: {"samples": [], "round_p50": [], "errors": 0, "rss": None, "version": set()})
    products = []
    round_sources = {}
    try:
        files = sorted(raw_json_files(raw))
    except OSError as exc:
        print(f"{exc.filename or raw}: cannot scan benchmark directory: {exc.strerror or exc}", file=sys.stderr)
        return 1
    for f in files:
        try:
            source = f.read_text(encoding="utf-8")
            d = json.loads(source, object_pairs_hook=unique_object)
        except json.JSONDecodeError as exc:
            print(f"{f}: {exc.msg} (line {exc.lineno}, column {exc.colno})", file=sys.stderr)
            return 1
        except DuplicateKeyError as exc:
            print(f"{f}: {exc}", file=sys.stderr)
            return 1
        except UnicodeDecodeError:
            print(f"{f}: expected UTF-8 JSON", file=sys.stderr)
            return 1
        except OSError as exc:
            print(f"{f}: cannot read benchmark JSON: {exc.strerror or exc}", file=sys.stderr)
            return 1
        except (ValueError, RecursionError) as exc:
            # JSON decoding may also hit Python's integer digit or nesting limit.
            print(f"{f}: invalid JSON: {exc}", file=sys.stderr)
            return 1
        if not isinstance(d, dict):
            print(f"{f}: expected a JSON object", file=sys.stderr)
            return 1
        raw_concurrency = d.get("concurrency")
        try:
            concurrency = int(raw_concurrency)
        except (TypeError, ValueError, OverflowError):
            concurrency = 0
        if (concurrency < 1 or isinstance(raw_concurrency, bool) or
                isinstance(raw_concurrency, float) and raw_concurrency != concurrency):
            print(f"{f}: concurrency must be a positive integer", file=sys.stderr)
            return 1
        for field in ("scenario", "load", "product"):
            if field not in d:
                print(f"{f}: missing required field {field!r}", file=sys.stderr)
                return 1
        for field in ("scenario", "product"):
            label = d[field]
            if not isinstance(label, str) or not label.strip():
                print(f"{f}: {field} must be a nonblank string", file=sys.stderr)
                return 1
        load = d["load"]
        if not (isinstance(load, str) and load.strip()
                or type(load) is int
                or isinstance(load, float) and math.isfinite(load)):
            print(f"{f}: load must be a nonblank string or a finite number", file=sys.stderr)
            return 1
        # Benchmark writers can serialize the same quantity as 64 or 64.0.
        # Keep opaque labels in their own namespace, even when they look numeric.
        label = str(load)
        if isinstance(load, str):
            load_key = (False, load)
        else:
            try:
                exact = numeric_load(source, load)
            except InvalidOperation:
                print(f"{f}: load must have a representable decimal value", file=sys.stderr)
                return 1
            load_key = (True, exact)
            if exact != Decimal(label):
                label = str(exact)
        del source
        version = str(d.get("version", "?"))
        # JSON permits escaped lone surrogates even when the input bytes
        # themselves are valid UTF-8. Reject unusable display labels while
        # reading the raw records, before writing even the table header.
        for field, value in (("scenario", d["scenario"]), ("load", label),
                             ("product", d["product"]), ("version", version)):
            try:
                value.encode("utf-8")
            except UnicodeEncodeError:
                print(f"{f}: {field} contains invalid Unicode (unpaired surrogate)",
                      file=sys.stderr)
                return 1
        key = (d["scenario"], load_key, concurrency, d["product"])
        if "round" in d:
            # One raw record represents a run; a copied file is not a repeat.
            # Legacy files without an ID cannot be checked for this ambiguity.
            round_id = d["round"]
            if type(round_id) is not int and not (isinstance(round_id, str) and round_id.strip()):
                print(f"{f}: round must be an integer or a nonblank string", file=sys.stderr)
                return 1
            identity = (*key, version, str(round_id))
            if identity in round_sources:
                print(f"{f}: duplicate benchmark round {round_id!r}; "
                      f"already recorded in {round_sources[identity]}", file=sys.stderr)
                return 1
            round_sources[identity] = f
        g = groups[key]
        g.setdefault("load_label", label)
        s = d.get("samples_ms", [])
        if not isinstance(s, list):
            print(f"{f}: samples_ms must be a list of finite nonnegative numbers", file=sys.stderr)
            return 1
        for i, sample in enumerate(s):
            if not valid_measurement(sample):
                print(f"{f}: samples_ms[{i}] must be a finite nonnegative number", file=sys.stderr)
                return 1
        if s:
            # The parsed samples belong to this run. Sort in place for the
            # round median, then reuse the first nonempty list as the pool.
            s.sort()
            g["round_p50"].append(_pct_sorted(s, 0.5))
            if g["samples"]:
                g["samples"].extend(s)
            else:
                g["samples"] = s
        errors = d.get("errors", 0)
        try:
            count = int(errors)
            if isinstance(errors, bool) or count < 0 or (
                isinstance(errors, float) and errors != count
            ):
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            print(f"{f}: errors must be a nonnegative integer", file=sys.stderr)
            return 1
        g["errors"] += count
        if (rss := d.get("rss_mb")) is not None:
            # Preserve the existing acceptance of numeric strings for RSS.
            if isinstance(rss, str):
                try:
                    rss = float(rss)
                except ValueError:
                    pass
            if not valid_measurement(rss):
                print(f"{f}: rss_mb must be a finite nonnegative number", file=sys.stderr)
                return 1
            # Only the peak is reported. Retain the first value on equal
            # measurements, as max() did (including the sign of zero).
            rss = float(rss)
            if g["rss"] is None or rss > g["rss"]:
                g["rss"] = rss
        if g["version"] and version not in g["version"]:
            prior = next(iter(g["version"]))
            print(f"{f}: mixed versions for {key!r}: {prior!r} and {version!r}; "
                  "separate the benchmark runs before comparing", file=sys.stderr)
            return 1
        g["version"].add(version)
        if d["product"] not in products:
            products.append(d["product"])
    if not groups:
        print("no raw files found", file=sys.stderr)
        return 1
    if a.baseline is not None and a.baseline not in products:
        print(f"unknown baseline {a.baseline!r}; expected a product from the raw files", file=sys.stderr)
        return 1
    base = a.baseline if a.baseline is not None else products[0]

    print(f"| scenario | load | conc | product | version | n | p50 ms | p95 ms | p99 ms | CV(p50) | err% | RSS MB | p50 vs {table_label(base)} |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    # Every group supplies up to three percentiles and may also be a baseline.
    # Sort the owned pooled measurements in place once; reuse the median
    # for every comparison without allocating a second list of sample references.
    medians = {}
    for key, g in groups.items():
        g["samples"].sort()
        medians[key] = _pct_sorted(g["samples"], 0.5) if g["samples"] else None
    for key in sorted(groups):
        sc, load_key, conc, prod = key
        g = groups[key]
        load = g["load_label"]
        n = len(g["samples"])
        p50 = medians[key]
        latencies = (f"{p50:.2f} | {_pct_sorted(g['samples'], 0.95):.2f} | {_pct_sorted(g['samples'], 0.99):.2f}"
                     if n else "- | - | -")
        rounds = g["round_p50"]
        mean = statistics.mean(rounds) if len(rounds) > 1 else None
        cv = statistics.pstdev(rounds) / mean if mean else None
        cv_text = f"{cv:.1%}" if cv is not None else "-"
        if cv is not None and cv > 0.10:
            cv_text += " ⚠不稳定"
        attempts = n + g["errors"]
        errp = f"{100 * g['errors'] / attempts:.1f}" if attempts else "-"
        base_p50 = medians.get((sc, load_key, conc, base))
        ratio = f"{p50 / base_p50:.2f}x" if p50 is not None and base_p50 else "-"
        rss = f"{g['rss']:.0f}" if g["rss"] is not None else "-"
        version = ",".join(sorted(g["version"]))
        print(f"| {table_label(sc)} | {table_label(load)} | {conc} | {table_label(prod)} | {table_label(version)} | {n} | "
              f"{latencies} | {cv_text} | {errp} | {rss} | {ratio} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
