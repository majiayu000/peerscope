"""Long reports should not retain a second list of every statement."""
from pathlib import Path
import importlib.util
import io
import sys
import tracemalloc
from contextlib import redirect_stdout, redirect_stderr

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts"


def test_many_statements_cli_retains_only_current_statement(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("scanner_many", SCRIPTS / "scan_claims.py")
    scan = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scan)
    # A single long generated Markdown table row / paragraph containing
    # numerous ordinary observations but only two assertions.
    report = tmp_path / "round.md"
    report.write_text("普通说明。 " * 60000 + "更快 [E2]。未实测领先。\n"
                      "v1.2 更好 [D3]; 维护中。\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["scan_claims.py", str(tmp_path)])
    stdout, stderr = io.StringIO(), io.StringIO()
    tracemalloc.start()
    try:
        with redirect_stdout(stdout), redirect_stderr(stderr):
            assert scan.main() == 0
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert stdout.getvalue() == ("round.md:1\t[[E2]]\t更快 [E2]。\n"
                                 "round.md:2\t[[D3]]\tv1.2 更好 [D3];\n")
    assert "2 条强结论" in stderr.getvalue()
    print(f"claim scan peak bytes={peak}")
    assert peak < 5_000_000


def test_statement_slices_match_previous_split(monkeypatch):
    from itertools import product
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import scan_claims as scan
    pieces = ["", "更快 [E2]", "a. b", "v1.2", "。", "；", "！？",
              "? ", "!\t", ". ", ";", " ;\u00a0", "未实测"]
    for parts in product(pieces, repeat=3):
        line = "".join(parts)
        expected = scan.STATEMENT_BREAK.split(line)
        assert list(scan.statements(line)) == expected
