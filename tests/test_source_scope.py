"""Checks for the shift-wide IP and account summary."""

from pathlib import Path
import unittest

from ingest import load_events
from source_scope import source_index


FLAGGED = "198.51.100.73"


def event(second, actor, status, action="login", ip=FLAGGED, service="console"):
    return {
        "id": f"evt-{second:04d}", "ts": f"2026-12-15T09:00:{second:02d}Z",
        "source": ip, "service": service, "actor": actor, "action": action,
        "status": status, "bytes": 100,
    }


class SourceScopeTests(unittest.TestCase):
    def test_demo_counts_the_view_outside_rule_evidence(self):
        events = load_events(Path(__file__).resolve().parents[1] / "fixtures" / "demo.ndjson")
        index = source_index(events)
        self.assertEqual(sum(s["total"] for s in index.values()), 213)
        self.assertEqual(index[FLAGGED], {
            "total": 11, "first": "2026-12-15T09:29:12Z", "last": "2026-12-15T09:32:06Z",
            "unnamed": 0, "accounts": [{
                "actor": "ops.lee", "events": 11, "successes": 3, "logins": 1,
                "rejections": 8, "views": 1, "exports": 1, "other": 0,
            }],
        })

    def test_full_address_and_actor_case_are_significant(self):
        events = [
            event(4, "ops.lee", 200), event(5, "ops.Lee", 403),
            event(6, "ops.lee", 401, ip="198.51.100.7"),
        ]
        index = source_index(events)
        self.assertEqual(index["198.51.100.7"]["total"], 1)
        self.assertEqual(index[FLAGGED]["total"], 2)
        a, b = index[FLAGGED]["accounts"]
        self.assertEqual((a["actor"], a["rejections"], a["successes"]), ("ops.Lee", 1, 0))
        self.assertEqual((b["actor"], b["rejections"], b["logins"]), ("ops.lee", 0, 1))

    def test_rejected_attempts_and_successful_access_across_services(self):
        events = [
            event(1, "first", 200), event(2, "second", 401), event(3, "second", 403),
            event(4, "third", 299, "lookup", service="api"),
            event(5, "third", 204, "webhook", service="webhook"),
        ]
        _, second, third = source_index(events)[FLAGGED]["accounts"]
        self.assertEqual((second["rejections"], second["successes"]), (2, 0))
        self.assertEqual((third["events"], third["successes"], third["logins"]), (2, 2, 0))

    def test_ambiguous_outcomes_are_neither_rejected_logins_nor_successes(self):
        events = [
            event(1, "actor", 199), event(2, "actor", 300), event(3, "actor", 500),
            event(4, "actor", 401, "view"), event(5, "actor", 403, "export"),
        ]
        account, = source_index(events)[FLAGGED]["accounts"]
        self.assertEqual(account["other"], 5)
        for key in ("successes", "logins", "views", "exports", "rejections"):
            self.assertEqual(account[key], 0)

    def test_unattributed_rows_count_toward_the_time_window(self):
        events = [
            event(1, None, 200, "lookup", service="api"),
            event(7, "middle", 200), event(9, None, 401),
        ]
        source = source_index(reversed(events))[FLAGGED]
        self.assertEqual((source["first"], source["last"]), (events[0]["ts"], events[-1]["ts"]))
        self.assertEqual((source["unnamed"], source["total"]), (2, 3))
        self.assertEqual(len(source["accounts"]), 1)
        self.assertEqual(source_index(events[:1])[FLAGGED]["accounts"], [])
        self.assertEqual(source_index([]), {})
