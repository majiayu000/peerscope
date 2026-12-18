"""Report generation renders each Markdown section from one read."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"
SPEC = importlib.util.spec_from_file_location("peerscope_build_report", SCRIPT)
REPORT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REPORT)


def test_build_reads_each_markdown_once(tmp_path, monkeypatch):
    intro, blank, nested = [tmp_path / path for path in (
        "00-README.md", "01-competitor-research.md", "eval/perf/SUMMARY.md")]
    nested.parent.mkdir(parents=True)
    for path, content in [(intro, "# Unique intro\n"), (blank, " \n"), (nested, "# Unique performance\n")]:
        path.write_text(content)
    read_text = Path.read_text
    reads = []

    def observe(path, *args, **kwargs):
        if path.suffix == ".md":
            reads.append(path)
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", observe)
    html = REPORT.build(tmp_path, "Test report", False).read_text()
    assert "Unique intro" in html
    assert "Unique performance" in html
    assert "竞品调研</button>" not in html
    assert reads == [intro, blank, nested]
