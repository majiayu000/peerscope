"""Quoted prose fence detection preserves text without copying quoted lines."""
import importlib.util
import itertools
import tracemalloc
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "peerscope" / "scripts" / "check_report.py"
spec = importlib.util.spec_from_file_location("report_quote_scan", SCRIPT)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


@pytest.mark.parametrize("char", ("x", "α"))
def test_quoted_long_prose_does_not_copy_suffix(char):
    source = "> " + char * 2_000_000
    tracemalloc.start()
    try:
        assert list(report.prose_lines(source)) == [(1, source)]
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    print(f"quoted prose {char!r} peak extra bytes: {peak}")
    assert peak < 64_000, peak


def test_nested_fence_quoting_preserves_prose_and_line_numbers():
    for marker, prefix, closer in itertools.product(
            ("```", "~~~", "````"), ("> ", "  > > ", ">>>"), ("", " ", "\t")):
        lines = [
            "before",
            prefix + marker + "python",
            prefix + "example text",
            prefix + marker + closer,
            prefix + "after",
            "outside",
        ]
        assert list(report.prose_lines("\n".join(lines))) == [
            (1, lines[0]), (5, lines[4]), (6, lines[5]),
        ]
    # A fence ends at a shallower quote container boundary; literal backticks
    # in an opener's info string still prevent a backtick fence from opening.
    lines = ["> > ~~~", "> > sample", "> shallow", "> ```bad`", "outside"]
    assert list(report.prose_lines("\n".join(lines))) == list(enumerate(lines, 1))[2:]
