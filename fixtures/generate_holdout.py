"""Generate a deterministic, fictional console and callback shift. Python 3.9+."""
from datetime import datetime, timedelta
import json
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
START = datetime(2026, 12, 21, 8)
DURATION = 90 * 60


def build():
    rng = Random(572093)
    rows = []
    cases = []

    def log(t, source, actor, action, status, size):
        service = {"lookup": "api", "webhook": "webhook"}.get(action, "console")
        row = dict(id=None, ts=(START + timedelta(seconds=t)).isoformat() + "Z",
                   service=service, source=source, actor=actor, action=action,
                   status=status, bytes=size)
        rows.append(row)
        return row

    def login(t, source, actor, status):
        size = rng.randint(507, 741) if status == 200 else rng.randint(78, 126)
        return log(t, source, actor, "login", status, size)

    def attempts(source, actor, start, offsets):
        return [login(start + delay, source, actor, rng.choice([401, 401, 403]))
                for delay in offsets]

    def callbacks(source, start, offsets):
        return [log(start + delay, source, None, "webhook",
                    rng.choice([401, 403]), rng.randint(57, 121))
                for delay in offsets]

    # The fictional office shares an egress address. Other staff work remotely.
    staff = {
        "ops.sola": "192.0.2.112",
        "ops.amari": "192.0.2.112",
        "ops.kwan": "192.0.2.112",
        "ops.javed": "192.0.2.124",
        "ops.verne": "192.0.2.191",
        "admin.rey": "192.0.2.173",
        "ops.mensah": "192.0.2.186",
        "admin.ellis": "192.0.2.203",
    }
    office = []
    for idx, (actor, source) in enumerate(staff.items()):
        start = 85 + 29 * idx
        if idx < 3:
            office.extend(attempts(source, actor, start - 50, (0, 25)))
        success = login(start, source, actor, 200)
        if idx < 3:
            office.append(success)
        t = start + rng.randint(4, 39)
        while t < DURATION:
            log(t, source, actor, "view", 200, rng.randint(1204, 21614))
            t += rng.randint(121, 486)
        log(rng.randint(500, 5110), source, actor, "export", 200,
            rng.randint(94127, 846102))

    for t in range(0, DURATION - 9, 17):
        host = rng.choice((132, 135, 146, 170, 229))
        status = rng.choices([200, 404, 503], weights=[92, 6, 2])[0]
        size = rng.randint(390, 31000) if status == 200 else rng.randint(64, 185)
        log(t + rng.randint(0, 9), f"198.51.100.{host}", None, "lookup", status, size)

    for t in range(0, DURATION - 17, 41):
        host = rng.choice((188, 189, 195))
        log(t + rng.randint(0, 17), f"203.0.113.{host}", None,
            "webhook", 200, rng.randint(14, 33))

    # Case descriptions refer to fictional exercise facts outside the event stream.
    def mark(rule, reason, evidence):
        cases.append((rule, reason, evidence))

    mark(None, "Three staff on the same office network confirmed routine sign-in retries.", office)

    actor, source = "ops.javed", "198.51.100.157"
    trail = attempts(source, actor, 11 * 60, (0, 18, 50, 79, 98, 138))
    trail.append(login(842, source, actor, 200))
    trail.append(log(872, source, actor, "view", 200, 7214))
    trail.append(log(995, source, actor, "export", 200, 10411632))
    mark("login_export",
         "The account owner denies the second session and the download.", trail)

    trail = callbacks("203.0.113.140", 24 * 60,
                      (0, 7, 19, 28, 31, 45, 58, 69, 77, 83, 94, 105, 110))
    mark("webhook_rejections",
         "The partner confirms this sender is unregistered. All reported requests were rejected.", trail)

    actor, source = "admin.ellis", "198.51.100.176"
    trail = attempts(source, actor, 29 * 60, (0, 43, 69, 104, 140, 186, 228))
    mark("login_burst",
         "The administrator denies the attempts. No successful sign-in from this source is recorded.", trail)

    actor, source = "ops.verne", "203.0.113.237"
    trail = [log(2512, source, actor, "view", 200, 14070),
             log(2546, source, actor, "export", 200, 18256713)]
    mark("large_export",
         "A data owner confirms this bulk export was unauthorized. Session origin is unknown.", trail)

    actor, source = "ops.mensah", "198.51.100.198"
    trail = attempts(source, actor, 57 * 60, (0, 42, 67, 170, 185, 216))
    trail.append(login(3742, source, actor, 200))
    trail.append(log(3795, source, actor, "view", 200, 9813))
    mark("login_success",
         "The user denies this successful session. The logs establish no export from its address.", trail)

    # A preapproved reporting run, and a partner recovering from a configuration error.
    actor = "admin.rey"
    trail = [log(1205, staff[actor], actor, "export", 200, 5967144)]
    mark(None,
         "The signed reporting schedule covers this export from the administrator's usual workstation.", trail)
    trail = callbacks("203.0.113.188", 49 * 60, (0, 2, 6, 14, 26, 43, 64, 96))
    trail.append(log(3058, "203.0.113.188", None, "webhook", 200, 16))
    mark(None,
         "The partner confirmed a temporary configuration problem and successful recovery.", trail)

    # A near-threshold event that merits human review even without a completed session.
    actor, source = "ops.kwan", "198.51.100.211"
    trail = attempts(source, actor, 77 * 60, (0, 68, 92, 186))
    mark("login_burst",
         "The user denied all four attempts from this second address. No success was recorded.", trail)

    rows.sort(key=lambda event: event["ts"])
    for n, event in enumerate(rows, 1):
        event["id"] = f"evt-{n:04d}"
    labels = [
        dict(ids=sorted(e["id"] for e in evidence), rule=rule, reason=reason)
        for rule, reason, evidence in cases
    ]
    labels.sort(key=lambda label: label["ids"][0])
    return rows, labels


if __name__ == "__main__":
    events, labels = build()
    (HERE / "holdout.ndjson").write_text(
        "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in events),
        encoding="utf-8",
    )
    (HERE / "holdout-labels.json").write_text(
        json.dumps(labels, indent=2) + "\n", encoding="utf-8",
    )
