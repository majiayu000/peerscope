#!/usr/bin/env python3
"""Unblind and score a desktop-session eval run.

Usage: aggregate.py <run_dir>
<run_dir> holds blind-key.json ({case: {"with": "X"|"Y", "without": ...}}) and
grade-<case>.json (judge output: {"X": {"grades": {id: {"pass": bool}}, "useful": n}, "Y": ...}).
A case's optional `graders` list pins the expected IDs before judging.
Prints a UTF-8 Markdown table and writes summary.json. Counts come from the files, never by hand.
"""
import json, pathlib, re, stat, sys, tempfile

def table_cell(value):
    """Keep display identifiers inside one Markdown cell without altering JSON."""
    value = str(value).replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    return re.sub(r"(\\*)\|", lambda match: match[1] * 2 + r"\|", value)


def checked_pair(case, labels, grades):
    """Validate a complete paired comparison before computing either score."""
    if not isinstance(labels, dict) or not isinstance(grades, dict):
        sys.exit(f"{case}: expected mappings for blind labels and judge output")
    for modern, legacy in (("with", "A(with_skill)"), ("without", "B(without_skill)")):
        if modern in labels and legacy in labels and labels[modern] != labels[legacy]:
            sys.exit(f"{case}: conflicting blind labels for {modern} and {legacy}")
    pair = {
        "with": labels.get("with", labels.get("A(with_skill)")),
        "without": labels.get("without", labels.get("B(without_skill)")),
    }
    if tuple(pair.values()) not in (("X", "Y"), ("Y", "X")):
        sys.exit(f"{case}: blind labels must assign X and Y once each")
    for label in pair.values():
        result = grades.get(label)
        if not isinstance(result, dict):
            sys.exit(f"{case}: missing judge result for {label}")
        marks = result.get("grades")
        if not isinstance(marks, dict) or not marks:
            sys.exit(f"{case}: expected nonempty grades for {label}")
        for name, mark in marks.items():
            if not name.strip():
                sys.exit(f"{case}: {label} grader IDs must not be blank")
            if not isinstance(mark, dict) or not isinstance(mark.get("pass"), bool):
                sys.exit(f"{case}: {label} grader {name} needs a boolean pass")
        useful = result.get("useful")
        if type(useful) not in (int, float) or not 1 <= useful <= 5:
            sys.exit(f"{case}: {label} useful must be a number from 1 to 5")
    if grades["X"]["grades"].keys() != grades["Y"]["grades"].keys():
        sys.exit(f"{case}: X and Y must be scored on the same graders")
    if "graders" in labels:
        expected = labels["graders"]
        if (not isinstance(expected, list) or not expected
                or any(not isinstance(name, str) or not name.strip() for name in expected)
                or len(set(expected)) != len(expected)):
            sys.exit(f"{case}: graders in blind-key.json must be a nonempty list of unique, nonblank IDs")
        # X and Y agree above; they can still agree on the wrong denominator.
        expected_ids = set(expected)
        actual = grades["X"]["grades"].keys()
        missing = sorted(expected_ids - actual)
        unexpected = sorted(actual - expected_ids)
        if missing or unexpected:
            sys.exit(f"{case}: grades differ from blind-key.json: missing={missing!r}, unexpected={unexpected!r}")
    return pair


def read_eval_json(path):
    def unique_object(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                sys.exit(f"{path.name}: duplicate JSON key {key!r}")
            obj[key] = value
        return obj

    try:
        if path.parent.is_file():
            sys.exit(f"{path.name}: evaluation input parent is not a directory")
        if path.is_dir():
            sys.exit(f"{path.name}: expected an evaluation file, got a directory")
        return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
    except IsADirectoryError:
        sys.exit(f"{path.name}: expected an evaluation file, got a directory")
    except NotADirectoryError:
        sys.exit(f"{path.name}: evaluation input parent is not a directory")
    except FileNotFoundError:
        sys.exit(f"{path.name}: missing evaluation input")
    except UnicodeDecodeError:
        sys.exit(f"{path.name}: expected UTF-8 JSON")
    except json.JSONDecodeError as exc:
        sys.exit(f"{path.name}: {exc.msg} (line {exc.lineno}, column {exc.colno})")


def main(run):
    run = pathlib.Path(run).expanduser()
    input_paths = [run / "blind-key.json"]
    key = read_eval_json(input_paths[0])
    if not isinstance(key, dict) or not key:
        sys.exit("blind-key.json: expected at least one case")
    rows, tot = [], {"with": [0, 0, 0, 0], "without": [0, 0, 0, 0]}
    for case, labels in key.items():
        grade_path = run / f"grade-{case}.json"
        g = read_eval_json(grade_path)
        input_paths.append(grade_path)
        for arm, lab in checked_pair(case, labels, g).items():
            r = g[lab]
            passed = [k for k, v in r["grades"].items() if v["pass"]]
            failed = [k for k, v in r["grades"].items() if not v["pass"]]
            t = tot[arm]; t[0] += len(passed); t[1] += len(passed) + len(failed); t[2] += r["useful"]; t[3] += 1
            rows.append((case, arm, f"{len(passed)}/{len(passed)+len(failed)}", r["useful"], ", ".join(failed) or "—"))
    # Finish the on-disk result before publishing a scoreboard to stdout.
    try:
        # Follow an existing output symlink as write_text did.
        target = (run / "summary.json").resolve()
        mode = None
        try:
            info = target.stat()
        except FileNotFoundError:
            pass
        else:
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                sys.exit("summary.json: expected a regular, single-link output file")
            # An ordinary output alias must not destroy a just-consumed input.
            for input_path in input_paths:
                if target.samefile(input_path):
                    sys.exit(f"summary.json: output aliases evaluation input {input_path.name}")
            with target.open("ab"):  # Verify write permission without truncating.
                pass
            mode = info.st_mode & 0o777
        with tempfile.TemporaryDirectory(dir=target.parent) as folder:
            staged = pathlib.Path(folder) / "summary.json"
            staged.write_text(json.dumps({"rows": rows, "totals": tot}, ensure_ascii=False, indent=1),
                              encoding="utf-8")
            if mode is not None:
                staged.chmod(mode)
            staged.replace(target)
    except (OSError, RuntimeError) as exc:
        sys.exit(f"summary.json: could not write evaluation summary: {exc}")

    print("| case | arm | pass | useful | failed |\n|---|---|---|---|---|")
    for r in rows:
        print("| " + " | ".join(map(table_cell, r)) + " |")
    for arm, (p, n, u, k) in tot.items():
        print(f"\n{arm}: {p}/{n} ({p/n:.0%}), useful avg {u/k:.1f}")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__); sys.exit(2)
    # Markdown output is a UTF-8 document, regardless of the console locale.
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1])
