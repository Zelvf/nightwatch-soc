"""Small, synthetic boundary tests. Run with python3 -m unittest discover -s tests."""

from copy import deepcopy
from datetime import datetime, timedelta
import unittest

from detections import detect


def event(second, **fields):
    at = datetime(2026, 12, 15, 9) + timedelta(seconds=second)
    return {
        "id": f"evt-{second:04d}",
        "ts": at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "service": "console",
        "action": "login",
        "source": "192.0.2.44",
        "actor": "ops.lee",
        "status": 401,
        "bytes": 0,
        **fields,
    }


def failures(*seconds):
    return [event(s) for s in seconds]


def export(second, **fields):
    return event(second, **{"action": "export", "status": 200, "bytes": 5_000_000, **fields})


def rejection(second, source="198.51.100.22"):
    return event(second, service="webhook", action="webhook", source=source, actor=None, status=403)


class DetectionTests(unittest.TestCase):
    def test_empty_and_ordinary_events(self):
        self.assertEqual(detect([]), [])
        self.assertEqual(detect([event(0, status=200), event(1, action="view", status=200)]), [])

    def test_fifth_rejection_exactly_at_five_minutes_counts(self):
        four = failures(0, 70, 140, 210)
        self.assertFalse(detect(four))
        self.assertFalse(detect(four + [event(301)]))
        case, = detect(four + [event(300, status=403)])
        self.assertEqual((case["rule"], case["severity"]), ("login_burst", "medium"))
        self.assertEqual(case["start"], event(0)["ts"])
        self.assertEqual(case["end"], event(300)["ts"])

    def test_unrelated_events_never_complete_a_login_burst(self):
        four = failures(0, 1, 2, 3)
        unrelated = [
            event(4, source="192.0.2.45"), event(5, actor="ops.pat"),
            event(6, action="view"), event(7, service="api"), event(8, status=500),
            *[event(s, actor=None) for s in range(9, 15)],
        ]
        self.assertFalse(detect(four + unrelated))

    def test_rolling_window_merges_overlaps_without_including_outliers(self):
        run = failures(500, 560, 620, 680, 740, 800, 860, 920)
        case, = detect([event(0), *run, event(1200)])
        self.assertEqual(case["evidence"], [e["id"] for e in run])

    def test_disjoint_bursts_remain_separate(self):
        first = failures(0, 1, 2, 3, 4)
        second = failures(600, 601, 602, 603, 604)
        high, medium = detect(first + second + [event(605, status=200)])
        self.assertEqual(high["rule"], "login_success")
        self.assertEqual(medium["rule"], "login_burst")
        self.assertEqual(medium["evidence"], [e["id"] for e in first])
        self.assertFalse(set(high["evidence"]) & set(medium["evidence"]))

    def test_success_window_starts_at_last_qualifying_failure(self):
        run = failures(0, 1, 2, 3, 4)
        high, = detect(run + [event(304, status=299)])
        self.assertEqual((high["rule"], high["severity"]), ("login_success", "high"))
        medium, = detect(run + [event(303), event(305, status=200)])
        self.assertEqual(medium["rule"], "login_burst")
        self.assertEqual(medium["end"], event(4)["ts"])

    def test_success_ends_a_sequence_and_never_upgrades_another_actor(self):
        run = failures(0, 1, 2, 3, 4)
        case, = detect(run + [
            event(5, status=200, actor="ops.pat"),
            event(6, status=200, source="192.0.2.99"),
            event(7, status=300),
        ])
        self.assertEqual(case["rule"], "login_burst")
        self.assertFalse(detect(run[:4] + [event(5, status=200), event(6)]))

    def test_full_chain_has_one_stable_case_id_and_only_matching_evidence(self):
        run = failures(0, 1, 2, 3, 4)
        success = event(8, status=204)
        big = export(608)
        medium, = detect(run)
        high, = detect(run + [success])
        case, = detect([*run, success, event(9, action="view"), export(10, bytes=99), big])
        self.assertEqual(medium["id"], high["id"])
        self.assertEqual(case["id"], medium["id"])
        self.assertEqual(set(case), {
            "id", "rule", "severity", "source", "actor", "service", "start", "end", "evidence"
        })
        self.assertEqual((case["rule"], case["severity"]), ("login_export", "critical"))
        self.assertEqual(case["end"], big["ts"])
        self.assertEqual(case["evidence"], [e["id"] for e in [*run, success, big]])

    def test_multiple_exports_cannot_extend_the_ten_minute_window(self):
        run = failures(0, 1, 2, 3, 4) + [event(10, status=200)]
        linked, separate = detect(run + [export(20), export(610), export(611)])
        self.assertEqual(linked["evidence"][-2:], ["evt-0020", "evt-0610"])
        self.assertEqual(separate["rule"], "large_export")
        self.assertEqual(separate["evidence"], ["evt-0611"])

    def test_exports_require_the_same_source_and_actor_to_escalate(self):
        run = failures(0, 1, 2, 3, 4) + [event(5, status=200)]
        cases = detect(run + [export(6, actor="ops.pat"), export(7, source="192.0.2.99")])
        self.assertEqual([c["rule"] for c in cases], ["login_success", "large_export", "large_export"])

    def test_only_successful_large_console_exports_qualify(self):
        case, = detect([export(1, status=403), export(2, bytes=4_999_999),
                        export(3, service="api"), export(4, status=206)])
        self.assertEqual((case["rule"], case["severity"]), ("large_export", "medium"))
        self.assertEqual(case["evidence"], ["evt-0004"])

    def test_webhook_threshold_is_inclusive_and_source_specific(self):
        nine = [rejection(i) for i in range(9)]
        self.assertFalse(detect(nine + [rejection(119, "192.0.2.6"), rejection(121)]))
        case, = detect(nine + [rejection(120), rejection(121)])
        self.assertEqual((case["rule"], case["severity"]), ("webhook_rejections", "high"))
        self.assertIsNone(case["actor"])
        self.assertEqual(len(case["evidence"]), 11)

    def test_same_second_ties_are_deterministic_and_input_is_untouched(self):
        rows = [event(4, id=f"evt-{i:04d}") for i in range(5)]
        rows += [event(4, id="evt-0005", status=200), export(4, id="evt-0006")]
        original = deepcopy(rows)
        result = detect(rows)
        self.assertEqual(result, detect(reversed(rows)))
        self.assertEqual(result[0]["rule"], "login_export")
        self.assertEqual(rows, original)


if __name__ == "__main__":
    unittest.main()
