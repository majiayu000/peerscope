"""CLI receipt and HTML use the same report.json snapshot."""

import importlib.util
import json
import re
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"
SPEC = importlib.util.spec_from_file_location("peerscope_report_snapshot", SCRIPT)
REPORT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REPORT)


def test_cli_renders_and_reports_the_same_snapshot(tmp_path, monkeypatch, capsys):
    (tmp_path / "present.png").write_bytes(b"synthetic media")
    config = tmp_path / "report.json"
    config.write_text(json.dumps({"samples": [{
        "id": "s1", "input": {"src": "present.png"}, "variants": [{"src": "missing.png"}],
    }]}))
    read_text = Path.read_text
    reads = []

    def observe(path, *args, **kwargs):
        if path == config:
            reads.append(path)
            if len(reads) > 1:
                return '{"samples": []}'
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", observe)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), str(tmp_path), "--copy-media"])
    assert REPORT.main() == 0
    receipt = json.loads(capsys.readouterr().out)
    rendered = Path(receipt["report"]).read_text()
    data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', rendered)[1])
    assert receipt["samples"] == len(data["samples"]) == 1
    assert receipt["missing_media"] == ["missing.png"]
    assert data["samples"][0]["input"]["src"] == "report_assets/s1/present.png"
    assert reads == [config]


def test_cli_markdown_only_output_has_no_samples(tmp_path, monkeypatch, capsys):
    (tmp_path / "00-README.md").write_text("# Summary\n")
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), str(tmp_path)])
    assert REPORT.main() == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["samples"] == 0 and receipt["missing_media"] == []
    assert "Summary" in Path(receipt["report"]).read_text()
