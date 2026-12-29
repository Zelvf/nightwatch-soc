"""Reproduce the published evaluation from a recorded blind AI review."""
import argparse
from collections import Counter
from datetime import datetime
import json

from evaluation import ROOT, evaluate_holdout, load_labels
from ingest import load_events

FOLDER = ROOT / "docs" / "evaluation"
SHIFT = ROOT / "fixtures" / "holdout.ndjson"
KEY = ROOT / "fixtures" / "holdout-labels.json"


def elapsed(start, end):
    parse = lambda text: datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")
    return int((parse(end) - parse(start)).total_seconds())


def assess():
    events = load_events(SHIFT)
    labels = load_labels(KEY, events)
    review = json.loads((FOLDER / "blind-review.json").read_text(encoding="utf-8"))
    log = (FOLDER / "timing.txt").read_text(encoding="utf-8").splitlines()
    if len(log) != len(review) + 2:
        raise ValueError("mismatched time log")
    start = log[0].split()[0]
    last = start
    index = {key: n for n, item in enumerate(labels) for key in item["ids"]}
    available = {e["id"] for e in events}
    observed = set()
    rows = []
    for decision, recorded in zip(review, log[1:-1]):
        when, action, ids = recorded.split()
        if (decision["decided"], decision["action"], decision["ids"]) != (when, action, ids.split(",")):
            raise ValueError("decision does not agree with time log")
        keys = set(decision["ids"])
        if not keys or not keys <= available or elapsed(last, when) < 0:
            raise ValueError("ambiguous or invalid decision evidence")
        available -= keys
        matched = {index[k] for k in keys if k in index}
        if len(matched) > 1 or observed & matched:
            raise ValueError("overlapping scenarios need manual adjudication")
        observed |= matched
        i = next(iter(matched), None)
        truth = "Unlabelled" if i is None else "Positive" if labels[i]["rule"] else "Negative"
        rows.append({**decision, "truth": truth, "label": i, "offset": elapsed(start, when),
                     "interval": elapsed(last, when)})
        last = when
    return rows, labels, elapsed(start, log[-1].split()[0])


def report():
    rows, labels, total = assess()
    result = evaluate_holdout(SHIFT, KEY)
    found = {d["label_index"]: d["outcome"] for d in result["details"]}
    lines = [
        "# Blind exercise | Results", "",
        "The frozen detector found **{} of {} incidents** in {} synthetic events. "
        "There were {} false alarms and {} misses. Precision was {:.1%} and recall was {:.1%}.".format(
            result["tp"], result["tp"] + result["fn"], result["events"], result["fp"],
            result["fn"], result["precision"], result["recall"]),
        "", "## Independent AI triage", "",
        "An AI reviewer received only the raw events. It recorded decisions before the "
        "scenario key was opened. Each group below is tied to a scenario by overlapping event IDs. "
        "A hold remains an open investigation. It receives no credit as an escalation.", "",
        "| Scenario type | Escalate | Hold | Close |",
        "| --- | ---: | ---: | ---: |",
    ]
    for truth in ("Positive", "Negative", "Unlabelled"):
        counts = Counter(row["action"] for row in rows if row["truth"] == truth)
        lines.append(f'| {truth} | {counts["escalate"]} | {counts["hold"]} | {counts["close"]} |')
    lines += [
        "", "Five positive scenarios were escalated. The reviewer held the four-denial case "
        "that the detector missed. Two benign scenarios remained on hold, including the approved "
        "export that triggered a false alarm. The shared gateway was closed. One API availability "
        "concern lay outside the scenario key and is reported separately.", "",
        "## Decision log", "",
        "| First record | AI decision | Confidence | Key | Detector | Elapsed | Interval |",
        "| --- | --- | --- | --- | --- | ---: | ---: |",
    ]
    for row in rows:
        anchor = row["ids"][0]
        n = int(anchor.split("-")[1])
        detector = found.get(row["label"], "no alert") if row["label"] is not None else "unscored"
        lines.append(f'| [{anchor}](../../fixtures/holdout.ndjson#L{n}) | {row["action"]} | '
                     f'{row["confidence"]} | {row["truth"]} | {detector.replace("_", " ")} | '
                     f'{row["offset"]} s | {row["interval"]} s |')
    lines += [
        "", f"The measured run took {total} seconds including final checks. Elapsed time starts "
        "at the first log entry. Intervals measure time since the preceding decision or start. "
        "They include shared analysis and tool time, so they cannot measure individual case effort "
        "or predict human response times.", "",
        "## Evidence and first actions", "",
    ]
    for row in rows:
        key = labels[row["label"]]["reason"] if row["label"] is not None else "No scenario label."
        lines.extend([f'### {row["ids"][0]} · {row["action"].title()}', "",
                      row["rationale"], "", "**Proposed action**  \n" + row["next"], "",
                      "**Key revealed after review**  \n" + key, ""])
    lines += [
        "## Limits and reproduction", "",
        "This small constructed shift is a functional test. The blind notes contain hypotheses. "
        "For example, a previous address is not proof of a usual session or device. Verify a "
        "specific session reference before simulating containment. The detector did not use the "
        "AI decisions or the key. Neither test establishes real-world effectiveness.", "",
        "Inspect the [original decisions](blind-review.json), [timing log](timing.txt) and "
        "[detection benchmark](../benchmark.md). Run `python3 scorecard.py --check` from the project root."
    ]
    return "\n".join(lines).replace("**  \n", "** · ") + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        if report() != (FOLDER / "scorecard.md").read_text(encoding="utf-8"):
            parser.exit(1, "scorecard out of date\n")
    else:
        print(report(), end="")


if __name__ == "__main__":
    main()
