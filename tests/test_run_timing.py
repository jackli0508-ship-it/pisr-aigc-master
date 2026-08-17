#!/usr/bin/env python3
import argparse
from contextlib import redirect_stdout
import importlib.util
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_timing.py"
SPEC = importlib.util.spec_from_file_location("run_timing", SCRIPT)
assert SPEC and SPEC.loader
TIMING = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TIMING)


class RunTimingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary.name) / "timings.json"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def run_quietly(self, function, **values) -> str:
        output = StringIO()
        with redirect_stdout(output):
            function(argparse.Namespace(**values))
        return output.getvalue()

    def initialize(self) -> None:
        self.run_quietly(
            TIMING.command_init,
            path=str(self.path),
            campaign_id="timing-test",
            backend="chatgpt-native-image",
            replace=False,
        )

    def document(self) -> dict:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_stage_event_updates_summary_and_finalizes(self) -> None:
        self.initialize()
        event = json.loads(
            self.run_quietly(
                TIMING.command_start,
                path=str(self.path),
                stage="imagen.anchor-generation",
                job_id="job-001",
                ratio="9x16",
                attempt=1,
                metadata_json='{"concurrency_limit": 3}',
            )
        )
        self.run_quietly(
            TIMING.command_finish,
            path=str(self.path),
            event_id=event["event_id"],
            status="succeeded",
            metadata_json='{"gate_pending": true}',
        )
        self.run_quietly(TIMING.command_finalize, path=str(self.path))
        document = self.document()
        self.assertEqual(document["summary"]["completed_event_count"], 1)
        self.assertEqual(
            document["summary"]["stage_event_counts"]["imagen.anchor-generation"], 1
        )
        self.assertEqual(document["summary"]["status_event_counts"]["succeeded"], 1)
        self.assertIsNotNone(document["summary"]["wall_clock_ms"])

    def test_resume_does_not_replace_existing_events(self) -> None:
        self.initialize()
        self.run_quietly(
            TIMING.command_start,
            path=str(self.path),
            stage="master.curation",
            job_id=None,
            ratio=None,
            attempt=1,
            metadata_json=None,
        )
        self.initialize()
        self.assertEqual(len(self.document()["events"]), 1)

    def test_finalize_rejects_running_events(self) -> None:
        self.initialize()
        self.run_quietly(
            TIMING.command_start,
            path=str(self.path),
            stage="master.plan-write",
            job_id=None,
            ratio=None,
            attempt=1,
            metadata_json=None,
        )
        with self.assertRaises(TIMING.TimingError):
            self.run_quietly(TIMING.command_finalize, path=str(self.path))

    def test_stalled_attempt_statuses_remain_distinct_in_summary(self) -> None:
        self.initialize()
        for attempt, status in enumerate(
            ("timed_out", "cancelled", "superseded"), start=1
        ):
            event = json.loads(
                self.run_quietly(
                    TIMING.command_start,
                    path=str(self.path),
                    stage="imagen.anchor-generation",
                    job_id="job-stall-test",
                    ratio="9x16",
                    attempt=attempt,
                    metadata_json=None,
                )
            )
            self.run_quietly(
                TIMING.command_finish,
                path=str(self.path),
                event_id=event["event_id"],
                status=status,
                metadata_json=None,
            )
        counts = self.document()["summary"]["status_event_counts"]
        self.assertEqual(counts["timed_out"], 1)
        self.assertEqual(counts["cancelled"], 1)
        self.assertEqual(counts["superseded"], 1)


if __name__ == "__main__":
    unittest.main()
