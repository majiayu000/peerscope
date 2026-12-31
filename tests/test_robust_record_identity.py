"""The published raw-record format must distinguish independent benchmark tasks."""
import itertools
import json
import re
from pathlib import Path


PROTOCOL = (Path(__file__).resolve().parents[1] / "skills" / "peerscope" /
            "references" / "eval-robustness.md")


def test_raw_record_address_preserves_each_task():
    doc = PROTOCOL.read_text(encoding="utf-8")
    template = re.search(r"`(eval/robust/raw/[^`]+\.json)`", doc).group(1)
    fields = {
        "product": ("a", "b"), "task_id": ("upload", "sync", "export"),
        "fault": ("offline",), "timing": ("start", "mid"),
        "intensity": ("low", "high"), "round": ("1", "2", "3"),
    }
    paths = set()
    for values in itertools.product(*fields.values()):
        record = dict(zip(fields, values))
        path = re.sub(r"<([^>]+)>", lambda m: record[m[1]], template)
        assert path not in paths, (record, path)
        paths.add(path)


def test_raw_record_example_identifies_its_task():
    doc = PROTOCOL.read_text(encoding="utf-8")
    example = json.loads(re.search(r"```json\s*\n(.*?)\n```", doc, re.S).group(1))
    assert isinstance(example.get("task_id"), str) and example["task_id"].strip()


def test_degraded_run_is_recordable_without_counting_as_recovered():
    guide = PROTOCOL.read_text(encoding="utf-8")
    example = json.loads(re.search(r"```json\s*\n(.*?)\n```", guide, re.S).group(1))
    allowed = set(example["outcome"].split("|"))
    # Same fault: one automatic recovery and one manual intervention, both intact.
    runs = [
        {"outcome": "recovered", "data_integrity": "ok"},
        {"outcome": "degraded", "data_integrity": "ok"},
    ]
    assert {run["outcome"] for run in runs} <= allowed
    r2 = next(line for line in guide.splitlines() if line.startswith("| R2 "))
    assert "`degraded`" in r2
