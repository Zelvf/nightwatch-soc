"""Validate development selection and reproduce the locked holdout results separately."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from detections import DEFAULT, Thresholds, detect
import evaluation
from fixtures.week import generate_shift, generate_week
from ingest import load_events


def scenario(ids, rule="login_burst"):
    return {"ids": ids, "rule": rule, "reason": "Synthetic test label."}


def alert(label, ids, rule="login_burst"):
    return {"id": label, "evidence": ids, "rule": rule}


class DevelopmentTests(unittest.TestCase):
    def test_week_uses_valid_separate_inputs(self):
        used = set()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "shift.ndjson"
            key = Path(directory) / "labels.json"
            for rows, labels in generate_week():
                self.assertEqual({e["service"] for e in rows}, {"api", "console", "webhook"})
                self.assertTrue(used.isdisjoint(e["id"] for e in rows))
                used.update(e["id"] for e in rows)
                path.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
                key.write_text(json.dumps(labels), encoding="utf-8")
                self.assertEqual(load_events(path), rows)
                self.assertEqual(evaluation.load_labels(key, rows), labels)
                result = evaluation.evaluate_holdout(path, key)
                self.assertEqual(result["alerts"], result["tp"] + result["fp"] + result["duplicates"])
                self.assertEqual(sum(label["rule"] is not None for label in labels),
                                 result["tp"] + result["fn"])
        self.assertEqual(len(used), 978)
        with self.assertRaises(ValueError):
            generate_shift(7)

    def test_selection_and_detection_never_read_the_external_key(self):
        with patch.object(evaluation, "load_labels", side_effect=AssertionError):
            self.assertEqual(evaluation.select_profile(), evaluation.FROZEN)
            self.assertEqual(evaluation.tuned_cases([]), [])
            report = evaluation.development()
        self.assertEqual((report["shifts"], report["scenarios"], report["selected"]),
                         (7, 31, "default"))
        self.assertEqual({name: [s[k] for k in ("tp", "fp", "fn", "loss")]
                          for name, s in report["profiles"].items()}, {
                              "default": [13, 9, 1, 12],
                              "sensitive": [14, 14, 0, 14],
                              "selective": [9, 1, 5, 16],
                          })
        self.assertEqual(sum(item["events"] for item in report["baseline"]), 874)

    def test_custom_thresholds_do_not_change_a_later_default_run(self):
        rows, _ = generate_shift(5)
        usual = detect(rows)
        custom = detect(rows, Thresholds(login_count=1, webhook_count=1, export_bytes=1))
        self.assertGreater(len(custom), len(usual))
        ids = [i for case in custom for i in case["evidence"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(usual, detect(rows, DEFAULT))
        for value in (False, 0, -1, 1.25, "12", 2**53):
            with self.assertRaises(ValueError):
                Thresholds(login_count=value)

    def test_deterministic_baseline_excludes_positive_scenarios(self):
        shifts = list(generate_week())
        positive = {key for _, labels in shifts for label in labels
                    if label["rule"] for key in label["ids"]}
        baseline = evaluation.development()["baseline"]
        self.assertEqual(sum(row["events"] for row in baseline) + len(positive), 978)
        self.assertEqual(shifts, list(generate_week()))
        self.assertEqual({row["role"]: row["max_export"] for row in baseline
                          if row["service"] == "console"}, {"admin": 7_500_000, "ops": 356_000})


class ScoreTests(unittest.TestCase):
    def test_replayed_alert_cannot_inflate_precision_or_recall(self):
        labels = [scenario(["a", "b"]), scenario(["c"]), scenario(["d"], None)]
        cases = [alert("1", ["a"]), alert("2", ["b"], "login_success"),
                 alert("3", ["d"]), alert("4", ["unlabeled"])]
        result = evaluation.score(cases, labels)
        self.assertEqual((result["tp"], result["fp"], result["fn"], result["duplicates"]),
                         (1, 2, 1, 1))
        self.assertEqual((result["precision"], result["recall"]), (0.25, 0.5))
        self.assertEqual(result["mismatches"], 0)

    def test_alert_crossing_labels_can_receive_credit_only_once(self):
        labels = [scenario(["a"]), scenario(["b", "c"], "login_success")]
        result = evaluation.score([alert("1", ["a", "b", "c"])], labels)
        self.assertEqual((result["tp"], result["fn"], result["mismatches"]), (1, 1, 1))
        matched, = [r for r in result["details"] if r["outcome"] == "hit"]
        self.assertEqual(matched["label_index"], 1)

    def test_undefined_metrics_are_null(self):
        result = evaluation.score([], [scenario(["a"], None)])
        self.assertIsNone(result["precision"])
        self.assertIsNone(result["recall"])

    def test_answer_key_validation_checks_duplicates_unknown_ids_and_shape(self):
        event = {"id": "a"}
        good = scenario(["a"])
        invalid = [
            {}, [], [None], [scenario([])], [scenario(["b"])], [scenario(["a"], "invalid")],
            [scenario(["a"], [])], [good, good], [dict(good, reason="")], [dict(good, extra=True)],
        ]
        with TemporaryDirectory() as directory:
            key = Path(directory) / "labels.json"
            for text in [json.dumps(obj) for obj in invalid] + ['{"ids":1,"ids":2}', "{"]:
                with self.subTest(text=text), self.assertRaises(ValueError):
                    key.write_text(text, encoding="utf-8")
                    evaluation.load_labels(key, [event])


class FrozenHoldoutTests(unittest.TestCase):
    def test_locked_evaluation_shift(self):
        folder = evaluation.ROOT / "fixtures"
        result = evaluation.evaluate_holdout(folder / "holdout.ndjson",
                                             folder / "holdout-labels.json")
        self.assertEqual((result["events"], result["scenarios"], result["alerts"]), (679, 9, 6))
        self.assertEqual((result["tp"], result["fp"], result["fn"]), (5, 1, 1))
        self.assertEqual((result["duplicates"], result["mismatches"]), (0, 0))
        self.assertAlmostEqual(result["precision"], 5 / 6)
        self.assertAlmostEqual(result["recall"], 5 / 6)
        exceptions = {row["outcome"]: row["first_id"] for row in result["details"]
                      if row["outcome"] != "hit"}
        self.assertEqual(exceptions, {"false_alarm": "evt-0160", "missed": "evt-0588"})
