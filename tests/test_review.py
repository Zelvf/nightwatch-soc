"""Keep worked material, fictional continuations and blind assessments separate."""
import json
import unittest

import build
from fixtures.generate_holdout import build as generate_holdout
from review import markdown


class ReviewTests(unittest.TestCase):
    def test_citations_and_original_outcome(self):
        shift = build.make_shift(build.FIXTURE)
        self.assertEqual(shift["reference_count"], 0)
        self.assertEqual(shift["version"], "f1d7e3ab1207bc32038aedd9")
        self.assertEqual(len(shift["worked"]), 4)
        self.assertEqual(len(shift["playbooks"]), 3)
        self.assertEqual(len(shift["shiftMetrics"]), 8)
        report = markdown(shift)
        self.assertIn("Unknown. HTTP 200", report)
        self.assertIn("12,800,000", report)
        self.assertNotIn("40,000", report)
        self.assertNotIn("req-103", report)
        self.assertEqual(report, (build.ROOT / "docs/incident-review.md").read_text(encoding="utf-8"))

    def test_holdout_reproduces_without_annotating_the_challenge(self):
        events, key = generate_holdout()
        folder = build.ROOT / "fixtures"
        challenge = build.make_shift(folder / "holdout.ndjson")
        self.assertEqual(challenge["events"], events)
        self.assertEqual(json.loads((folder / "holdout-labels.json").read_text(encoding="utf-8")), key)
        page = build.render(challenge)
        self.assertNotIn("worked", challenge)
        self.assertNotIn("tabletop", challenge)
        self.assertNotIn("req-103", page)
        for item in key:
            self.assertNotIn(item["reason"], page)
        with self.assertRaises(ValueError):
            markdown(challenge)

    def test_custom_input_does_not_inherit_a_report_or_new_evidence(self):
        demo = build.make_shift(build.FIXTURE)
        demo["events"][0]["bytes"] += 1
        custom = build.assemble_shift(demo["events"])
        self.assertNotIn("worked", custom)
        self.assertNotIn("tabletop", custom)
        self.assertNotEqual(custom["version"], demo["version"])

    def test_week_comparison_counts_and_playbook_coverage(self):
        shift = build.make_shift(build.FIXTURE)
        week = shift["shiftMetrics"][:-1]
        self.assertEqual(sum(day["stats"]["Total events"] for day in week), 978)
        self.assertEqual(shift["shiftMetrics"][-1]["stats"]["Cases"], 4)
        for book in shift["playbooks"]:
            self.assertEqual(set(book), {"title", "lead", "verify", "escalate", "contain", "recover", "close"})
