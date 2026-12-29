"""Checks for the time and identity boundaries of source IP comparisons."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import unittest

from context_ip import compare_sources, main
from detections import detect
from ingest import load_events


HOME = "192.0.2.44"
FLAGGED = "198.51.100.73"


def time_at(second):
    return f"2026-12-15T09:00:{second:02d}Z"


CASE = {
    "id": "example", "service": "console", "actor": "ops.lee", "source": FLAGGED,
    "start": time_at(10), "end": time_at(20),
}


def action(label, second, source=HOME, **changes):
    return {
        "id": label, "ts": time_at(second), "service": "console", "action": "view",
        "source": source, "actor": "ops.lee", "status": 200, "bytes": 120, **changes,
    }


class SourceComparisonTests(unittest.TestCase):
    def test_unnamed_and_non_console_cases_have_no_comparison(self):
        cases = [{**CASE, "actor": None}, {**CASE, "service": "webhook"}]
        for case in cases:
            self.assertIsNone(compare_sources([], case))

    def test_unrelated_successes_and_failed_requests_cannot_establish_history(self):
        events = [
            action("a", 1, FLAGGED, actor="ops.kim"),
            action("b", 2, FLAGGED, service="api"),
            action("c", 3, FLAGGED, status=401),
            action("d", 4, FLAGGED, status=300),
            action("e", 5, FLAGGED, status=199),
            action("f", 10, FLAGGED),
            action("g", 11, actor=None),
            action("h", 13, status=403),
            action("i", 14, service="webhook"),
            action("j", 21, FLAGGED),
        ]
        expected = {"prior_count": 0, "prior_sources": [], "seen_before": False,
                    "other_during": [], "prior_ids": []}
        self.assertEqual(compare_sources(events, CASE), expected)
        self.assertEqual(compare_sources([], CASE), expected)

    def test_inclusive_case_boundaries_and_tied_events(self):
        events = [
            action("end", 20), action("c", 10), action("late", 21),
            action("a", 10), action("pre", 9), action("same", 12, FLAGGED),
        ]
        original = deepcopy(events)
        context = compare_sources(events, CASE)
        self.assertEqual(context["prior_ids"], ["pre"])
        self.assertEqual(context["other_during"], ["a", "c", "end"])
        self.assertEqual(events, original)
        self.assertEqual(compare_sources(reversed(events), CASE), context)

    def test_frequency_first_then_address_and_any_prior_match(self):
        events = [
            action("a", 1, FLAGGED, action="login", status=299),
            action("c", 3, "192.0.2.55"), action("b", 2, HOME, status=204),
            action("d", 3, "192.0.2.55"),
        ]
        context = compare_sources(events, CASE)
        self.assertTrue(context["seen_before"])
        self.assertEqual(context["prior_ids"], ["a", "b", "c", "d"])
        self.assertEqual(context["prior_count"], 4)
        self.assertEqual(context["prior_sources"], [
            {"source": "192.0.2.55", "count": 2, "first": time_at(3), "last": time_at(3)},
            {"source": HOME, "count": 1, "first": time_at(2), "last": time_at(2)},
            {"source": FLAGGED, "count": 1, "first": time_at(1), "last": time_at(1)},
        ])

    def test_demo_separates_earlier_activity_from_the_alert(self):
        events = load_events(Path(__file__).resolve().parents[1] / "fixtures" / "demo.ndjson")
        cases = detect(events)
        by_rule = {c["rule"]: compare_sources(reversed(events), c) for c in cases}
        self.assertEqual(by_rule["login_export"], {
            "prior_count": 4,
            "prior_sources": [{"source": HOME, "count": 4,
                               "first": "2026-12-15T09:01:04Z", "last": "2026-12-15T09:22:56Z"}],
            "seen_before": False,
            "other_during": ["evt-0120"],
            "prior_ids": ["evt-0003", "evt-0026", "evt-0044", "evt-0082"],
        })
        self.assertTrue(by_rule["large_export"]["seen_before"])
        self.assertEqual(by_rule["login_burst"]["prior_count"], 0)
        self.assertIsNone(by_rule["webhook_rejections"])

    def test_cli_defaults_and_explicit_selection(self):
        demo = Path(__file__).resolve().parents[1] / "fixtures" / "demo.ndjson"
        cases = detect(load_events(demo))
        with redirect_stdout(StringIO()) as output:
            main([])
        result = json.loads(output.getvalue())
        self.assertEqual(result["case_id"], cases[0]["id"])
        self.assertEqual(result["actor"], "ops.lee")
        self.assertEqual(result["source"], FLAGGED)
        self.assertFalse(result["comparison"]["seen_before"])
        with redirect_stdout(StringIO()) as output:
            main(["--input", str(demo), "--case", cases[1]["id"]])
        self.assertIsNone(json.loads(output.getvalue())["comparison"])

    def test_cli_rejects_unknown_case_without_printing_input(self):
        with redirect_stderr(StringIO()) as error, self.assertRaises(SystemExit) as exit_info:
            main(["--case", "unknown-case-id"])
        self.assertEqual(exit_info.exception.code, 2)
        self.assertIn("case ID not found", error.getvalue())
        self.assertNotIn("unknown-case-id", error.getvalue())
