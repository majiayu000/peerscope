"""The root report must preserve the evidence addressed by nested Markdown tabs."""
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.append(dict(attrs)["href"])


def test_perf_citations_still_address_their_original_files(tmp_path):
    root = tmp_path / "round"
    perf = root / "eval" / "perf"
    (perf / "raw").mkdir(parents=True)
    (perf / "raw" / "run(1).json").write_text('{"p50": 1}', encoding="utf-8")
    (root / "eval" / "notes.md").write_text("notes", encoding="utf-8")
    (root / "00-README.md").write_text("[Overview](overview.md)", encoding="utf-8")
    raw = "raw/run(1).json?size=1&detail=2#row"
    unchanged = ["https://example.test/source", "//example.test/source", "/shared/info", "#section", "?tab=1"]
    (perf / "SUMMARY.md").write_text(
        f"| Raw | Notes |\n|---|---|\n| [E5] [Run]({raw}) | [Notes](../notes.md) |\n"
        + "\n".join(f"- [Reference]({uri})" for uri in unchanged),
        encoding="utf-8",
    )
    subprocess.run([sys.executable, str(SCRIPT), str(root)], check=True)
    moved = root.rename(tmp_path / "relocated")
    page = moved / "report.html"
    links = Links()
    links.feed(page.read_text(encoding="utf-8"))

    overview, measurement, notes, *others = links.hrefs
    assert overview == "overview.md"
    for href, destination in [(measurement, raw), (notes, "../notes.md")]:
        assert urljoin(page.as_uri(), href) == urljoin((moved / "eval/perf/SUMMARY.md").as_uri(), destination)
    assert others == unchanged
