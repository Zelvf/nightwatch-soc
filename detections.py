"""Correlate validated Nightwatch events in one offline batch.

Input IDs are unique. Timestamps are UTC to the second. At equal timestamps
the event ID breaks ties, so shuffling the input cannot change the cases.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256


LOGIN_COUNT = 5
LOGIN_WINDOW = timedelta(minutes=5)
SUCCESS_WINDOW = timedelta(minutes=5)
EXPORT_WINDOW = timedelta(minutes=10)
EXPORT_BYTES = 5_000_000
WEBHOOK_COUNT = 10
WEBHOOK_WINDOW = timedelta(minutes=2)


@dataclass(frozen=True)
class Thresholds:
    """Counts and bytes for one run. Time windows never change across profiles."""
    login_count: int = LOGIN_COUNT
    webhook_count: int = WEBHOOK_COUNT
    export_bytes: int = EXPORT_BYTES

    def __post_init__(self):
        for count in (self.login_count, self.webhook_count, self.export_bytes):
            if type(count) is not int or not 1 <= count <= 2**53 - 1:
                raise ValueError("thresholds must be positive safe integers")


DEFAULT = Thresholds()

SEVERITY = {
    "login_burst": "medium",
    "login_success": "high",
    "login_export": "critical",
    "large_export": "medium",
    "webhook_rejections": "high",
}


def _bursts(rows, count, window):
    """Yield the union of each set of overlapping, qualifying time windows."""
    start = end = None
    for right in range(count - 1, len(rows)):
        left = right - count + 1
        if rows[right][0] - rows[left][0] > window:
            continue
        if end is None:
            start = left
        elif left > end:
            yield rows[start:end + 1]
            start = left
        end = right
    if end is not None:
        yield rows[start:end + 1]


def _case(rule, rows):
    first = rows[0][1]
    # Anchor on the first event so a later escalation preserves the case ID.
    anchor = sha256(first["id"].encode("utf-8")).hexdigest()[:12].upper()
    return {
        "id": "NW-" + anchor,
        "rule": rule,
        "severity": SEVERITY[rule],
        "source": first["source"],
        "actor": None if rule == "webhook_rejections" else first["actor"],
        "service": first["service"],
        "start": first["ts"],
        "end": rows[-1][1]["ts"],
        "evidence": [event["id"] for _, event in rows],
    }


def _escalate(case, rule, event):
    case["rule"] = rule
    case["severity"] = SEVERITY[rule]
    case["end"] = event["ts"]
    case["evidence"].append(event["id"])


def detect(events, thresholds=DEFAULT):
    """Return cases in severity order, without changing the supplied events.

    Successful logins close an attempt sequence for one account and source.
    Large exports link to the most recent qualifying success for that pair.
    The ten-minute clock starts at the success and never resets on export.
    """
    cases = []
    failures = defaultdict(list)
    rejections = defaultdict(list)
    successes = {}
    for event in sorted(events, key=lambda e: (e["ts"], e["id"])):
        service = event["service"]
        action = event["action"]
        source = event["source"]
        actor = event["actor"]
        rejected = event["status"] in (401, 403)
        successful = 200 <= event["status"] < 300
        when = datetime.fromisoformat(event["ts"].replace("Z", "+00:00"))

        if service == "webhook" and action == "webhook" and rejected:
            rejections[source].append((when, event))
        if service != "console":
            continue

        key = (actor, source)
        if action == "login" and actor:
            if rejected:
                failures[key].append((when, event))
            elif successful:
                attempts = failures.pop(key, [])
                last_end = None
                for run in _bursts(attempts, thresholds.login_count, LOGIN_WINDOW):
                    cases.append(_case("login_burst", run))
                    last_end = run[-1][0]
                # Even with login_count=1, one success upgrades at most one case.
                if last_end is not None and when - last_end <= SUCCESS_WINDOW:
                    _escalate(cases[-1], "login_success", event)
                    successes[key] = (when, cases[-1])
        elif action == "export" and successful and event["bytes"] >= thresholds.export_bytes:
            match = successes.get(key)
            if match and when - match[0] <= EXPORT_WINDOW:
                _escalate(match[1], "login_export", event)
            else:
                cases.append(_case("large_export", [(when, event)]))

    for attempts in failures.values():
        for run in _bursts(attempts, thresholds.login_count, LOGIN_WINDOW):
            cases.append(_case("login_burst", run))
    for attempts in rejections.values():
        for run in _bursts(attempts, thresholds.webhook_count, WEBHOOK_WINDOW):
            cases.append(_case("webhook_rejections", run))

    priority = {"critical": 0, "high": 1, "medium": 2}
    return sorted(cases, key=lambda c: (priority[c["severity"]], c["start"], c["id"]))
