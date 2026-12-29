"""CV(p50) uses a population of nonempty round medians, not pooled requests."""
import json
import os
from pathlib import Path
import subprocess
import sys

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/bench_summary.py"


def test_round_stability_decision(tmp_path):
    cases = {
        # Unequal round sizes with strong within-round variation: medians 9,11,9,11.
        "boundary": ([[1, 9, 100], [11] * 8, [9], [11]], "10.0%"),
        # Raw CV just exceeds 10%, even though it rounds to the same displayed value.
        "above": ([[8999], [11001], [8999], [11001]], "10.0% ⚠不稳定"),
        "stable": ([[2, 10, 100], [], [10], [10]], "0.0%"),
        "only-one-measured": ([[], [5], []], "-"),
        "zero-mean": ([[0], [0], [0]], "-"),
    }
    for product, (rounds, _) in cases.items():
        for i, samples in enumerate(rounds):
            record = {"product": product, "scenario": "read", "load": "low",
                      "concurrency": 1, "round": i, "samples_ms": samples,
                      "errors": 0 if samples else 1}
            (tmp_path / f"{product}-{i}.json").write_text(json.dumps(record), encoding="utf-8")

    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            env=dict(os.environ, PYTHONIOENCODING="utf-8"),
                            capture_output=True, encoding="utf-8", check=True)
    header, _, *rows = result.stdout.splitlines()
    fields = [s.strip() for s in header.strip("|").split("|")]
    product_idx, cv_idx = fields.index("product"), fields.index("CV(p50)")
    actual = {}
    for row in rows:
        fields = [s.strip() for s in row.strip("|").split("|")]
        actual[fields[product_idx]] = fields[cv_idx]
    assert actual == {product: expected for product, (_, expected) in cases.items()}
