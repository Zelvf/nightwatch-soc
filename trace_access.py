"""Select specific event pairs for comparison without inferring identity from timing."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import datetime

from identity import compare_pair


def _seconds(left, right):
    # Both inputs are validated UTC timestamps, resolved to whole seconds.
    return int((datetime.fromisoformat(right["ts"][:-1]) -
                datetime.fromisoformat(left["ts"][:-1])).total_seconds())


def _closest_crossing(rows, source):
    """A minimum-distance pair across two groups must occur at a boundary."""
    best = None
    previous = None
    for row in rows:
        if previous and (previous["source"] == source) != (row["source"] == source):
            gap = _seconds(previous, row)
            if best is None or gap < best[0]:
                best = gap, previous, row
        previous = row
    return best


def trace_cases(events, cases, refs):
    """Compute bounded, pair-specific findings from a single loaded shift."""
    history = defaultdict(list)
    times = defaultdict(list)
    by_id = {}
    for e in sorted(events, key=lambda x: (x["ts"], x["id"])):
        by_id[e["id"]] = e
        if e["service"] == "console" and e["actor"] and 200 <= e["status"] < 300:
            history[e["actor"]].append(e)
            times[e["actor"]].append(e["ts"])

    def pair(kind, a, b):
        return {
            "kind": kind, "left": a["id"], "right": b["id"],
            "seconds": _seconds(a, b), **compare_pair(refs, a["id"], b["id"]),
        }

    result = {}
    for case in cases:
        actor, source = case["actor"], case["source"]
        if case["service"] != "console" or not actor:
            continue
        findings = []
        rows = history[actor]
        start = bisect_left(times[actor], case["start"])
        end = bisect_right(times[actor], case["end"])
        matched = [by_id[key] for key in case["evidence"]]
        login = next((e for e in matched if e["action"] == "login" and
                      200 <= e["status"] < 300), None)
        if login:
            # Use an actual earlier sign-in, not an arbitrary request from that IP.
            previous = next((rows[i] for i in range(start - 1, -1, -1)
                             if rows[i]["source"] != source and rows[i]["action"] == "login"), None)
            if previous:
                findings.append(pair("sign_ins", previous, login))
        crossing = _closest_crossing(rows[start:end], source)
        if crossing:
            findings.append(pair("closest", crossing[1], crossing[2]))
        if login:
            export = next((e for e in matched if e["action"] == "export"), None)
            if export:
                findings.append(pair("export", login, export))
        result[case["id"]] = findings
    return result
