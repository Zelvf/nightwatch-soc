"""Guard the separation of outcomes, detector results and review decisions."""
from collections import Counter
import unittest

import scorecard


class ScorecardTests(unittest.TestCase):
    def test_complete_blind_review_and_timing(self):
        rows, labels, seconds = scorecard.assess()
        self.assertEqual({r["label"] for r in rows if r["label"] is not None}, set(range(len(labels))))
        self.assertEqual(seconds, 92)
        self.assertEqual(sum(r["interval"] for r in rows), rows[-1]["offset"])
        self.assertLessEqual(rows[-1]["offset"], seconds)
        self.assertTrue(all(r["confidence"] and r["next"] and r["rationale"] for r in rows))

    def test_hold_is_not_counted_as_escalated(self):
        rows, _, _ = scorecard.assess()
        self.assertEqual(Counter((row["truth"], row["action"]) for row in rows),
                         {("Positive", "escalate"): 5, ("Positive", "hold"): 1,
                          ("Negative", "hold"): 2, ("Negative", "close"): 1,
                          ("Unlabelled", "hold"): 1})
        self.assertEqual(scorecard.report(),
                         (scorecard.FOLDER / "scorecard.md").read_text(encoding="utf-8"))
