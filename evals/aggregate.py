#!/usr/bin/env python3
"""Unblind and score a desktop-session eval run.

Usage: aggregate.py <run_dir>
<run_dir> holds blind-key.json ({case: {"with": "X"|"Y", "without": ...}}) and
grade-<case>.json (judge output: {"X": {"grades": {id: {"pass": bool}}, "useful": n}, "Y": ...}).
Prints a markdown table and writes summary.json. Counts come from the files, never by hand.
"""
import json, pathlib, sys

def main(run):
    run = pathlib.Path(run).expanduser()
    key = json.loads((run / "blind-key.json").read_text())
    rows, tot = [], {"with": [0, 0, 0, 0], "without": [0, 0, 0, 0]}
    for case, labels in key.items():
        g = json.loads((run / f"grade-{case}.json").read_text())
        for arm in ("with", "without"):
            lab = labels.get(arm) or labels.get("A(with_skill)" if arm == "with" else "B(without_skill)")
            r = g[lab]
            passed = [k for k, v in r["grades"].items() if v["pass"]]
            failed = [k for k, v in r["grades"].items() if not v["pass"]]
            t = tot[arm]; t[0] += len(passed); t[1] += len(passed) + len(failed); t[2] += r.get("useful", 0); t[3] += 1
            rows.append((case, arm, f"{len(passed)}/{len(passed)+len(failed)}", r.get("useful"), ", ".join(failed) or "—"))
    print("| case | arm | pass | useful | failed |\n|---|---|---|---|---|")
    for r in rows:
        print("| " + " | ".join(map(str, r)) + " |")
    for arm, (p, n, u, k) in tot.items():
        print(f"\n{arm}: {p}/{n} ({p/n:.0%}), useful avg {u/k:.1f}")
    (run / "summary.json").write_text(json.dumps({"rows": rows, "totals": tot}, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__); sys.exit(2)
    main(sys.argv[1])
