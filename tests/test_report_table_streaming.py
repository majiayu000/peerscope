"""Table rendering must retain only bounded parsed rows."""
import importlib.util
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"
spec = importlib.util.spec_from_file_location("table_report", SCRIPT)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def test_many_table_rows_are_rendered_incrementally(monkeypatch):
    count = 1024
    original = report.table_cells
    parsed = live = peak = 0

    class TrackedRow(list):
        def __init__(self, values):
            nonlocal live, peak
            super().__init__(values)
            live += 1
            peak = max(peak, live)

        def __del__(self):
            nonlocal live
            live -= 1

    def track(line):
        nonlocal parsed
        parsed += 1
        return TrackedRow(original(line))

    monkeypatch.setattr(report, "table_cells", track)
    source = "| Name | Value | Notes |\n|---|:---:|---:|\n" + "\n".join(
        f"| sample {i} | {i} | stable & ready |" for i in range(count)
    )
    output = report.md_to_html(source)
    expected = ['<div class="tw"><table><thead><tr><th>Name</th><th>Value</th>'
                '<th>Notes</th></tr></thead><tbody>']
    expected.extend(
        f"<tr><td>sample {i}</td><td>{i}</td><td>stable &amp; ready</td></tr>"
        for i in range(count)
    )
    expected.append("</tbody></table></div>")
    assert output == "\n".join(expected)
    assert parsed == count + 2
    assert live == 0
    print(f"parsed rows: {parsed}; peak simultaneous parsed rows: {peak}")
    assert peak <= 3


def test_row_boundaries_and_optional_alignment():
    cases = [
        ("| a | b |", ["<th>a</th><th>b</th>"], []),
        ("| a | b |\n|---|---|", ["<th>a</th><th>b</th>"], []),
        ("| a | b |\n|---|\n|---|---|", ["<th>a</th><th>b</th>"],
         ["<td>---</td>", "<td>---</td><td>---</td>"]),
        ("| a | b |\n| x | y |\n| --- | --- |", ["<th>a</th><th>b</th>"],
         ["<td>x</td><td>y</td>", "<td>---</td><td>---</td>"]),
    ]
    for markdown, head, body in cases:
        expected = ['<div class="tw"><table><thead><tr>' + "".join(head) +
                    '</tr></thead><tbody>']
        expected.extend(f"<tr>{row}</tr>" for row in body)
        expected.append("</tbody></table></div>")
        assert report.md_to_html(markdown + "\n\nDone\n| next |") == (
            "\n".join(expected) + "\n<p>Done</p>\n"
            '<div class="tw"><table><thead><tr><th>next</th></tr></thead><tbody>\n'
            "</tbody></table></div>"
        )
