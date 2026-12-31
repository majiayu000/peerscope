"""Exercise the score publisher with a bounded synthetic write failure."""
import json
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "evals" / "aggregate.py"


class SummaryPublicationTests(unittest.TestCase):
    def test_failed_write_preserves_previous_summary_and_withholds_table(self):
        try:
            import resource
        except ImportError:
            self.skipTest("requires POSIX file size limits")
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder)
            (run / "blind-key.json").write_text('{"demo":{"with":"X","without":"Y"}}')
            arm = {"grades": {"one": {"pass": True}}, "useful": 4}
            (run / "grade-demo.json").write_text(json.dumps({"X": arm, "Y": arm}))
            summary = run / "summary.json"
            summary.write_bytes(b"prior successful result")
            before = set(run.iterdir())

            def limit_output_files():
                signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
                resource.setrlimit(resource.RLIMIT_FSIZE, (64, 64))

            args = [sys.executable, str(SCRIPT), str(run)]
            result = subprocess.run(args, preexec_fn=limit_output_files, capture_output=True)
            self.assertEqual(summary.read_bytes(), b"prior successful result")
            self.assertEqual(result.returncode, 1)
            self.assertFalse(result.stdout)
            self.assertIn(b"summary.json: could not write evaluation summary", result.stderr)
            self.assertEqual(set(run.iterdir()), before)

            summary.unlink()
            fresh = subprocess.run(args, preexec_fn=limit_output_files, capture_output=True)
            self.assertEqual(fresh.returncode, 1)
            self.assertFalse(fresh.stdout)
            self.assertFalse(summary.exists())
            self.assertEqual(set(run.iterdir()), before - {summary})

            summary.write_bytes(b"previous")
            summary.chmod(0o600)
            retry = subprocess.run(args, capture_output=True)
            self.assertEqual(retry.returncode, 0, retry.stderr)
            self.assertIn(b"with: 1/1 (100%)", retry.stdout)
            self.assertEqual(json.loads(summary.read_bytes())["totals"]["with"], [1, 1, 4, 1])
            self.assertEqual(summary.stat().st_mode & 0o777, 0o600)

    def test_linked_summary_keeps_link_and_updates_target(self):
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder)
            (run / "blind-key.json").write_text('{"demo":{"with":"X","without":"Y"}}')
            arm = {"grades": {"one": {"pass": True}}, "useful": 4}
            (run / "grade-demo.json").write_text(json.dumps({"X": arm, "Y": arm}))
            target = run / "saved.json"
            target.write_bytes(b"previous")
            alias = run / "summary.json"
            try:
                alias.symlink_to(target.name)
            except (NotImplementedError, OSError) as exc:
                self.skipTest(f"symlinks unavailable: {exc}")
            result = subprocess.run([sys.executable, str(SCRIPT), str(run)], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(alias.is_symlink())
            self.assertEqual(json.loads(target.read_bytes())["totals"]["with"], [1, 1, 4, 1])
