#!/usr/bin/env python3
"""Create or resume a peerscope workspace and open a new round.

Usage:
  init_workspace.py <workspace_root> --stage {0,1,2,3,G} --name <product> [--tier quick|standard|deep] [--date YYYYMMDD]

Stage G is the growth overlay: it opens a -sG round with 04-growth.md and does
not change the main stage.

<workspace_root> is the directory that will hold state.json (default convention:
<project>/docs/peerscope, or ~/peerscope/<product> before a repo exists).
Existing workspace settings remain intact. Omitting --tier reuses the saved tier
for the same round, or standard for a new round.
"""
import argparse
import datetime as dt
import json
import math
import os
import pathlib
import shutil
import sys

ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"

PREMISE_TEMPLATE = {
    "product": "",
    "from_scratch": None,
    "baseline": "",
    "scope": "",
    "out_of_scope": "",
    "intent": "",
    "known_peers": [],
    "resources": "",
    "confirmed": False,
    "confirmed_by": "",  # "user" only when the user actually confirmed; "assumed" when proceeding on assumptions
}


class DuplicateStateKey(ValueError):
    pass


def finite_state_number(token):
    # Reject nonstandard constants and exponents that float() would turn into infinity.
    value = float(token)
    if not math.isfinite(value):
        raise OverflowError("non-finite or out-of-range number in saved state")
    return value


def unique_state_object(pairs):
    """Do not discard saved data before a resume rewrites the state file."""
    state = {}
    for key, value in pairs:
        if key in state:
            raise DuplicateStateKey(f"duplicate JSON key {key!r}")
        state[key] = value
    return state


def calendar_date(value: str) -> str:
    message = "expected a valid calendar date in YYYYMMDD format"
    if len(value) != 8 or not value.isascii() or not value.isdigit():
        raise argparse.ArgumentTypeError(message)
    try:
        dt.date(int(value[:4]), int(value[4:6]), int(value[6:]))
    except ValueError:
        raise argparse.ArgumentTypeError(message) from None
    return value


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--stage", choices=["0", "1", "2", "3", "G"], required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--tier", choices=["quick", "standard", "deep"],
                    help="round tier (default: saved tier, otherwise standard)")
    ap.add_argument("--plan", action="store_true", help="plan round: only 00-README is created (no empty 01-03 templates)")
    ap.add_argument("--date", type=calendar_date, default=dt.date.today().strftime("%Y%m%d"))
    a = ap.parse_args()

    # Unix decodes argv with surrogateescape when the filesystem locale is
    # ASCII. Recover UTF-8 product names without touching normal Unicode.
    if any("\udc80" <= ch <= "\udcff" for ch in a.name):
        try:
            a.name = os.fsencode(a.name).decode("utf-8")
        except UnicodeError:
            ap.error("--name must be valid UTF-8")

    root = pathlib.Path(a.root).expanduser().resolve()
    state_path = root / "state.json"
    if state_path.exists():
        # Resume must not seed files or rewrite an unreadable/malformed state.
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"),
                               object_pairs_hook=unique_state_object,
                               parse_float=finite_state_number, parse_constant=finite_state_number)
        except (DuplicateStateKey, OverflowError) as exc:
            print(f"{state_path}: {exc}", file=sys.stderr)
            return 1
        except json.JSONDecodeError as exc:
            print(f"{state_path}: invalid JSON ({exc.msg}, line {exc.lineno}, column {exc.colno})", file=sys.stderr)
            return 1
        except UnicodeDecodeError:
            print(f"{state_path}: expected UTF-8 JSON", file=sys.stderr)
            return 1
        except OSError as exc:
            print(f"{state_path}: cannot read saved state ({exc.strerror})", file=sys.stderr)
            return 1
        if not isinstance(state, dict):
            print(f"{state_path}: expected a JSON object", file=sys.stderr)
            return 1
        for field, kind in (("premise", dict), ("peers", list), ("rounds", list), ("tiers", dict)):
            if field == "tiers" and field not in state:  # old workspaces omitted tiers
                continue
            if not isinstance(state.get(field), kind):
                expected = "object" if kind is dict else "array"
                print(f"{state_path}: {field} must be a JSON {expected}", file=sys.stderr)
                return 1
        # Missing confirmation means undecided in legacy workspaces. Never
        # describe an assumption, or a truthy non-boolean, as user-confirmed.
        premise = state["premise"]
        confirmed = premise.get("confirmed", False)
        if not isinstance(confirmed, bool):
            print(f"{state_path}: premise.confirmed must be a JSON boolean", file=sys.stderr)
            return 1
        if confirmed and premise.get("confirmed_by") != "user":
            print(f'{state_path}: premise.confirmed=true requires premise.confirmed_by="user"', file=sys.stderr)
            return 1
        resumed = True
    else:
        state = {
            "name": a.name,
            "premise": dict(PREMISE_TEMPLATE, product=a.name),
            "peers": [],
            "rubric": {"version": 1, "dimensions": []},
            "rules": [],
            "available_skills": [],
            "rounds": [],
        }
        resumed = False

    round_id = f"{a.date}-s{a.stage}"
    tiers = state.setdefault("tiers", {})
    tier = a.tier if a.tier is not None else tiers.get(round_id, "standard")
    if tier not in ("quick", "standard", "deep"):
        print(f"{state_path}: invalid saved tier for {round_id}", file=sys.stderr)
        return 1
    if a.stage != "G":
        state["stage"] = int(a.stage)
    tiers[round_id] = tier
    if round_id not in state["rounds"]:
        state["rounds"].append(round_id)
    # JSON accepts escaped lone surrogates. Encode before creating any files
    # so an unwritable key/value cannot leave a partial round or empty state.
    try:
        state_bytes = (json.dumps(state, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    except UnicodeEncodeError:
        print(f"{state_path}: invalid Unicode (unpaired surrogate in workspace state)", file=sys.stderr)
        return 1

    rdir = root / "rounds" / round_id
    if tier == "quick" or a.plan:
        seeds = {}
    elif a.stage == "G":
        seeds = {"04-growth.md": ASSETS / "report-growth.md"}
    else:
        seeds = {"01-competitor-research.md": ASSETS / "report-research.md"}
        if a.stage != "0" and tier == "deep":  # stage 0: no product yet; standard: ledger only on request
            seeds["03-catchup-ledger.md"] = ASSETS / "catchup-ledger.md"
    headings = ("00-README.md",) if a.stage == "G" or tier == "quick" or a.plan else ("00-README.md", "02-my-plan.md")
    for name in (*seeds, *headings):
        dst = rdir / name
        if dst.exists() and not dst.is_file():
            print(f"{dst}: expected a report file", file=sys.stderr)
            return 1

    (root / "competitors").mkdir(parents=True, exist_ok=True)
    for sub in ("eval", "evidence"):
        (rdir / sub).mkdir(parents=True, exist_ok=True)
    for name, src in seeds.items():
        dst = rdir / name
        if not dst.exists():
            shutil.copy(src, dst)
    product_name = state.get("name", a.name)
    for name in headings:
        dst = rdir / name
        if not dst.exists():
            dst.write_text(f"# {product_name} — {name[3:-3]} — {round_id}\n", encoding="utf-8")

    state_path.write_bytes(state_bytes)

    prev = [r for r in state["rounds"] if r != round_id]
    result = {
        "workspace": str(root),
        "round": str(rdir),
        "resumed": resumed,
        "previous_rounds": prev,
        "premise_confirmed": state["premise"].get("confirmed", False),
        "peers": len(state["peers"]),
        "tier": tier,
    }
    output = json.dumps(result, ensure_ascii=False, indent=2)
    # Narrow streams can reject or replace Unicode after the workspace has
    # been written. Check strict encodability and escape JSON if necessary.
    try:
        output.encode(sys.stdout.encoding or "utf-8")
    except UnicodeEncodeError:
        output = json.dumps(result, indent=2)
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
