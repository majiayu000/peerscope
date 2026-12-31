"""The growth protocol must retain independently recoverable product histories."""
import csv
import io
import re
from pathlib import Path

GUIDE = Path(__file__).resolve().parents[1] / "skills/peerscope/references/stage-g-growth.md"


def timeline(rows):
    g3 = GUIDE.read_text(encoding="utf-8").split("**G3 ", 1)[1].split("**G4 ", 1)[0]
    header, = [s for s in re.findall(r"`([^`\n]+)`", g3) if "," in s and "metric" in s]
    fields = [name.strip() for name in header.split(",")]
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    # Timeline order is not an identifier: parallel lanes may finish in either order.
    for row in sorted(rows, key=lambda r: (r["at"], str(r.get("value", "")), r.get("event_url", ""))):
        writer.writerow(row)
    stream.seek(0)
    return list(csv.DictReader(stream))


def measurement(product, at, value):
    return dict(product_id=product, kind="metric", at=at, date=at[:10], metric="downloads/day", value=value)


def test_swapping_two_product_curves_changes_the_archived_evidence():
    rows = [measurement("A", "2026-04-01", 1), measurement("B", "2026-04-01", 9),
            measurement("A", "2026-04-02", 9), measurement("B", "2026-04-02", 1)]
    swapped = [dict(r, product_id={"A": "B", "B": "A"}[r["product_id"]]) for r in rows]
    assert timeline(rows) != timeline(swapped)


def test_intraday_measurements_preserve_the_observed_instant():
    before = measurement("A", "2026-04-01T08:00:00Z", 3)
    after = measurement("A", "2026-04-01T18:00:00Z", 3)
    assert timeline([before]) != timeline([after])


def test_simultaneous_events_do_not_duplicate_the_metric_or_drop_unknowns():
    at = "2026-04-01T08:00:00Z"
    event = dict(product_id="A", kind="event", at=at, date=at[:10], event="launch")
    rows = timeline([measurement("A", at, 7),
                     dict(event, event_url="https://example.invalid/one", event_engagement=0),
                     dict(event, event_url="https://example.invalid/two", event_engagement="NA")])
    assert [r["value"] for r in rows if r.get("kind") == "metric"] == ["7"]
    assert {(r["event_url"], r["event_engagement"]) for r in rows if r.get("kind") == "event"} == {
        ("https://example.invalid/one", "0"), ("https://example.invalid/two", "NA")}
