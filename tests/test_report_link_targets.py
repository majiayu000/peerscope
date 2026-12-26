import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


def test_report_citations_keep_their_literal_destination(tmp_path):
    urls = [
        "https://example.com/优势?format=缺口&lang=zh",
        "https://example.com/持平#不可比",
        "https://example.com/source",
        "https://example.com/search?q=**literal**",
    ]
    (tmp_path / "00-README.md").write_text(
        f"# Findings\n[优势]({urls[0]})\n"
        f"| Status | Citation |\n|---|---|\n| 持平 | [**Reference**]({urls[1]}) |\n"
        f"[Ordinary source]({urls[2]})\n"
        f"**[Query source]({urls[3]})**\n"
        "代码 `优势` 与普通缺口。\n",
        encoding="utf-8",
    )
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    page = (tmp_path / "report.html").read_text(encoding="utf-8")

    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.hrefs = []

        def handle_starttag(self, tag, attrs):
            if tag == "a":
                self.hrefs.append(dict(attrs).get("href"))

    links = Links()
    links.feed(page)
    assert links.hrefs == urls
    assert '<span class="v v-win">优势</span></a>' in page
    assert "<strong>Reference</strong></a>" in page
    assert "</a></strong>" in page
    assert "<code>优势</code>" in page
    assert '<span class="v v-gap">缺口</span>' in page


def test_report_citations_keep_balanced_parentheses(tmp_path):
    urls = [
        "https://en.wikipedia.org/wiki/Rust_(programming_language)",
        "https://example.org/Topic_(outer_(inner))?format=one&lang=en",
        "https://example.org/ordinary",
    ]
    (tmp_path / "00-README.md").write_text(
        f"[Rust]({urls[0]}) and [Nested]({urls[1]}) then [Ordinary]({urls[2]})\n"
        "[Broken](https://example.org/Topic_(unclosed)\n",
        encoding="utf-8",
    )
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    page = (tmp_path / "report.html").read_text(encoding="utf-8")

    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.hrefs = []

        def handle_starttag(self, tag, attrs):
            if tag == "a":
                self.hrefs.append(dict(attrs).get("href"))

    links = Links()
    links.feed(page)
    assert links.hrefs == urls
    assert "</a> and " in page and "</a> then " in page
    assert "[Broken](https://example.org/Topic_(unclosed)" in page
