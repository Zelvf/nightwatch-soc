"""End-to-end checks for the bundled Nightwatch shift."""

import json
from pathlib import Path
import tempfile
import unittest

import build
from fixtures.generate_demo import generate_demo


class ShiftTests(unittest.TestCase):
    def setUp(self):
        self.shift = build.make_shift(build.FIXTURE)

    def test_bundled_fixture_reproduces_the_complete_shift(self):
        generated = list(generate_demo())
        self.assertEqual(len(generated), 213)
        lines = build.FIXTURE.read_text(encoding="utf-8").splitlines()
        self.assertEqual([json.loads(line) for line in lines], generated)
        self.assertEqual(self.shift["events"], generated)

    def test_queue_order_and_exact_evidence(self):
        expected = [
            ("critical", "login_export", "ops.lee", "198.51.100.73",
             [105, 106, 108, 109, 112, 114, 115, 117, 118, 126]),
            ("high", "webhook_rejections", None, "203.0.113.22",
             [60, 61, 62, 64, 65, 67, 69, 70, 71, 72, 73, 75]),
            ("medium", "large_export", "admin.rao", "192.0.2.12", [43]),
            ("medium", "login_burst", "ops.chen", "203.0.113.61",
             [160, 162, 163, 165, 168, 171]),
        ]
        cases = self.shift["cases"]
        self.assertEqual(len(cases), len(expected))
        events = {e["id"]: e for e in self.shift["events"]}
        for case, (level, rule, actor, source, numbers) in zip(cases, expected):
            with self.subTest(rule=rule):
                self.assertEqual((case["severity"], case["rule"]), (level, rule))
                self.assertEqual((case["actor"], case["source"]), (actor, source))
                ids = [f"evt-{n:04d}" for n in numbers]
                self.assertEqual(case["evidence"], ids)
                self.assertEqual(case["start"], events[ids[0]]["ts"])
                self.assertEqual(case["end"], events[ids[-1]]["ts"])

    def test_version_ignores_input_order_but_tracks_non_alert_activity(self):
        rows = list(generate_demo())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "replay.ndjson"

            def replay():
                text = "".join(json.dumps(row) + "\n" for row in reversed(rows))
                path.write_text(text, encoding="utf-8")
                return build.make_shift(path)

            self.assertEqual(replay(), self.shift)
            rows[0]["bytes"] += 1
            changed = replay()
            self.assertEqual(changed["cases"], self.shift["cases"])
            self.assertNotEqual(changed["version"], self.shift["version"])
            self.assertEqual(replay(), changed)
