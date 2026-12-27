"""Keep report diagnostics and line boundaries while bounding line storage."""
import importlib.util
import itertools
import subprocess
import sys
import tracemalloc
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "peerscope" / "scripts" / "check_report.py"
spec = importlib.util.spec_from_file_location("check_report_streamed", SCRIPT)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def test_prose_splitlines_parity_at_chunk_boundaries():
    separators = ("\n", "\r", "\r\n", "\v", "\f", "\x1c", "\x1d", "\x1e", "\x85",
                  "\u2028", "\u2029")
    cases = ["", "plain", "\r\n"]
    for sep in separators:
        # Exercise both sides of a chunk cut, including between the two
        # codepoints of CRLF, and empty lines immediately after a boundary.
        for length in (65534, 65535, 65536, 65537):
            cases.append("a" * length + sep + sep + "β" + sep)
    cases.append("".join("value" + sep for sep in itertools.islice(itertools.cycle(separators), 19000)))
    for source in cases:
        assert list(report.prose_lines(source)) == list(enumerate(source.splitlines(), 1))


def test_late_legend_and_fences_across_chunks(tmp_path):
    path = tmp_path / "report.md"
    lines = ["评级 E3", "x" * 65515, "> ~~~markdown", "> HN 1234567", "> 图例",
             "> ~~~", "HN 7654321", "图例：E3"]
    path.write_text("\u2028".join(lines), encoding="utf-8")
    p = subprocess.run([sys.executable, str(SCRIPT), str(path)], capture_output=True, text=True)
    assert p.returncode == 1
    assert p.stdout.count("report.md:") == 1
    assert "report.md:7\t" in p.stdout and "7654321" in p.stdout
    assert "1234567" not in p.stdout and "Traceback" not in p.stderr


def test_large_report_does_not_retain_all_prose_lines(tmp_path):
    path = tmp_path / "large.md"
    data = b"| fixture | measured result |\n" * 20000
    path.write_bytes(data)
    size = len(data)
    del data
    tracemalloc.start()
    try:
        assert report.check_file(path, path) == 0
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    # Reading the file still requires one decoded snapshot. Include the
    # temporary read buffer and a native split chunk, but not 20k line tuples.
    print(f"report peak bytes={peak}, input={size}")
    assert peak < 3 * size + 200_000, peak
