"""Reproducible threshold selection, plus optional scoring on an independent shift."""

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
import json
from pathlib import Path

from detections import DEFAULT, SEVERITY, Thresholds, detect
from fixtures.week import generate_week
from ingest import MAX_FILE_BYTES, load_events

ROOT = Path(__file__).resolve().parent
PROFILES = {
    "default": DEFAULT,
    "sensitive": Thresholds(4, 8, 4_000_000),
    "selective": Thresholds(6, 12, 7_000_000),
}


def _unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field in label file")
    return obj


def load_labels(path, events):
    """Read an external answer key. Each event can belong to just one scenario."""
    with Path(path).open("rb") as file:
        raw = file.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise ValueError("answer key too large")
    try:
        labels = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (ValueError, RecursionError):
        raise ValueError("invalid answer key JSON") from None
    if not isinstance(labels, list) or not labels:
        raise ValueError("expected a nonempty list of labels")
    remaining = {e["id"] for e in events}
    for position, label in enumerate(labels, 1):
        if not isinstance(label, dict) or set(label) != {"rule", "ids", "reason"}:
            raise ValueError(f"label {position}: expected rule, ids and reason")
        rule, ids, reason = label["rule"], label["ids"], label["reason"]
        if rule is not None and (not isinstance(rule, str) or rule not in SEVERITY):
            raise ValueError(f"label {position}: invalid rule")
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 1000:
            raise ValueError(f"label {position}: invalid rationale")
        if not isinstance(ids, list) or not ids:
            raise ValueError(f"label {position}: expected a list of event IDs")
        for event_id in ids:
            if not isinstance(event_id, str) or event_id not in remaining:
                raise ValueError(f"label {position}: repeated or unknown event ID")
            remaining.remove(event_id)
    return labels


def score(cases, labels):
    """Incident-level credit, with separate accounting for duplicate alerts.

    Map each alert to the positive scenario with the most shared event IDs.
    Break ties by matching rule, then answer-key order. Credit only the best
    alert for each scenario. A rule mismatch still finds the incident.
    """
    by_id = {key: i for i, label in enumerate(labels) for key in label["ids"]}
    positive = {i for i, label in enumerate(labels) if label["rule"] is not None}
    matched = defaultdict(list)
    details = []

    def record(outcome, case, index):
        details.append({
            "outcome": outcome, "case_id": case["id"] if case else None,
            "label_index": index, "expected": labels[index]["rule"] if index is not None else None,
            "actual": case["rule"] if case else None,
        })

    for case in cases:
        overlaps = Counter(by_id[e] for e in set(case["evidence"]) if e in by_id)
        candidates = positive.intersection(overlaps)
        if not candidates:
            index = min(overlaps, key=lambda i: (-overlaps[i], i)) if overlaps else None
            record("false_alarm", case, index)
            continue
        index = min(candidates, key=lambda i: (
            -overlaps[i], labels[i]["rule"] != case["rule"], i))
        matched[index].append((case["rule"] != labels[index]["rule"], -overlaps[index], case))

    for index in sorted(positive):
        if index not in matched:
            record("missed", None, index)
            continue
        ranked = sorted(matched[index], key=lambda item: (item[0], item[1], item[2]["id"]))
        for position, (_, _, case) in enumerate(ranked):
            record("duplicate" if position else "hit", case, index)

    counts = Counter(row["outcome"] for row in details)
    true = counts["hit"]
    alerts = true + counts["false_alarm"] + counts["duplicate"]
    return {
        "tp": true, "fp": counts["false_alarm"], "fn": counts["missed"],
        "duplicates": counts["duplicate"],
        "mismatches": sum(row["outcome"] == "hit" and row["actual"] != row["expected"]
                          for row in details),
        "precision": true / alerts if alerts else None,
        "recall": true / len(positive) if positive else None,
        "details": details,
    }


def _loss(result):
    # Synthetic triage policy. Missed incidents cost three unnecessary reviews.
    return 3 * result["fn"] + result["fp"] + result["duplicates"] + result["mismatches"]


def _baseline(week):
    """Summarize routine workload, including approved jobs and planned downtime."""
    grouped = defaultdict(list)
    for events, labels in week:
        excluded = {key for label in labels if label["rule"] for key in label["ids"]}
        for event in events:
            if event["id"] not in excluded:
                role = event["actor"].split(".")[0] if event["actor"] else "unassigned"
                grouped[event["service"], role].append(event)

    rows = []
    for (service, role), events in sorted(grouped.items()):
        exports = [e["bytes"] for e in events if e["action"] == "export" and 200 <= e["status"] < 300]
        rows.append({
            "service": service, "role": role, "events": len(events),
            "rejected": sum(e["status"] in (401, 403) for e in events),
            "exports": len(exports), "min_export": min(exports, default=None),
            "max_export": max(exports, default=None),
        })
    return rows


def development():
    """Score each profile on seven independent shifts, micro-averaging the results."""
    week = list(generate_week())
    labels = [label for _, key in week for label in key]
    results = {}
    for name, thresholds in PROFILES.items():
        cases = [c for events, _ in week for c in detect(events, thresholds)]
        result = score(cases, labels)
        result.pop("details")
        results[name] = {**result, "loss": _loss(result), "thresholds": asdict(thresholds)}
    # Stable profile order prefers the existing settings in a tie.
    selected = min(results, key=lambda name: results[name]["loss"])
    return {"shifts": len(week), "events": sum(len(rows) for rows, _ in week),
            "scenarios": len(labels), "baseline": _baseline(week), "profiles": results,
            "selected": selected}


def select_profile():
    """Select from development data only, never from an evaluation shift."""
    return PROFILES[development()["selected"]]


# Explicit lock, set after scoring development only. A selection change must
# be reviewed rather than silently changing a subsequent holdout replay.
FROZEN = Thresholds(login_count=5, webhook_count=10, export_bytes=5_000_000)


def tuned_cases(events):
    """Apply the frozen thresholds, with no access to any labels."""
    return detect(events, FROZEN)


def evaluate_holdout(path, key):
    """Predict before loading the separate answer key."""
    events = load_events(path)
    cases = tuned_cases(events)
    labels = load_labels(key, events)
    result = score(cases, labels)
    for row in result["details"]:
        if row["label_index"] is not None:
            label = labels[row["label_index"]]
            row["first_id"] = label["ids"][0]
            row["reason"] = label["reason"]
    return {"events": len(events), "scenarios": len(labels), "alerts": len(cases), **result}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--holdout", action="store_true",
                        help="reveal the separate evaluation score and its answer key")
    args = parser.parse_args(argv)
    report = {"development": development(), "frozen": asdict(FROZEN)}
    if PROFILES[report["development"]["selected"]] != FROZEN:
        parser.error("development selection changed; review the frozen profile before scoring")
    if args.holdout:
        folder = ROOT / "fixtures"
        try:
            report["holdout"] = evaluate_holdout(folder / "holdout.ndjson",
                                                  folder / "holdout-labels.json")
        except (OSError, ValueError) as error:
            parser.error(str(error))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
