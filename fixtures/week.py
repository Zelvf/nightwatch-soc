"""Independent development shifts and their separate synthetic review labels.

The detector receives only the eight event fields. Membership in a scheduled
job, maintenance interval or reviewed incident is available only to the scorer.
"""
from datetime import datetime, timedelta


# Each entry covers a one-hour shift starting at 09:00 UTC. Sizes use bytes.
APPROVED_EXPORTS = (4_200_000, 5_400_000, 5_300_000, 6_400_000, 4_600_000, 6_800_000, 7_500_000)
MAINTENANCE = {0: 8, 2: 10, 5: 11}
CALLBACK_INCIDENTS = {1: 10, 3: 11, 4: 12, 6: 15}
OFF_SCHEDULE = {0: 8_700_000, 3: 8_000_000, 5: 6_900_000}


def generate_shift(day):
    """Return (events, labels) for a zero-based development day from 0 to 6."""
    if type(day) is not int or day not in range(7):
        raise ValueError("expected a development day from 0 to 6")
    start = datetime(2026, 12, 1, 9) + timedelta(days=day)
    rows, labels = [], []

    def add(second, action, ip, actor=None, status=200, size=640):
        service = {"lookup": "api", "webhook": "webhook"}.get(action, "console")
        event_id = f"t{day + 1}-{len(rows) + 1:04d}"
        rows.append({
            "id": event_id, "ts": (start + timedelta(seconds=second)).isoformat() + "Z",
            "service": service, "source": ip, "actor": actor, "action": action,
            "status": status, "bytes": size,
        })
        return event_id

    def label(ids, rule, reason):
        labels.append({"ids": ids, "rule": rule, "reason": reason})

    shared = "192.0.2.31"
    admin = "192.0.2.12"
    for i, actor in enumerate(("admin.audit", "ops.rio", "ops.gin")):
        addr = admin if not i else shared
        add(20 + i * 10, "login", addr, actor)
        for j in range(9):
            add(100 + 350 * j + 5 * i, "view", addr, actor, size=1800 + day * 50 + j)
    for i in range(60):
        add(60 * i + 8, "lookup", "203.0.113.88", size=960 + 40 * day + i)
    for i in range(20):
        add(180 * i + 23, "webhook", "198.51.100.12", size=18)
    add(260, "export", shared, "ops.rio", size=170_000 + day * 31_000)

    approved = add(600, "export", admin, "admin.audit", size=APPROVED_EXPORTS[day])
    label([approved], None, "Approved daily audit job at 09:10 UTC.")
    # Two people using one egress address. Never pool their rejections.
    retries = []
    for i, actor in enumerate(("ops.rio", "ops.gin")):
        tries = (3, 4, 5, 4, 2, 5, 3)[day] if not i else 3
        retries.extend(add(900 + n * 12 + i, "login", shared, actor, 401, 70)
                       for n in range(tries))
        retries.append(add(970 + i, "login", shared, actor))
    label(retries, None, "Support confirmed both users retried from a shared office address.")

    maintenance = day in MAINTENANCE
    count = MAINTENANCE[day] if maintenance else CALLBACK_INCIDENTS[day]
    callbacks = [add(1200 + i * 7, "webhook", "198.51.100.12", status=403, size=45)
                 for i in range(count)]
    if maintenance:
        label(callbacks, None, "The owner confirmed a planned callback interruption at 09:20 UTC.")
    else:
        label(callbacks, "webhook_rejections", "Unscheduled delivery failure requires follow-up.")

    pair = ("203.0.113.17", "ops.gin")
    hits = [add(1800 + i * 12, "login", *pair, status=401, size=98)
            for i in range((9, 7, 5, 6, 7, 4, 7)[day])]
    rule = ("login_export", "login_success", "login_burst")[day % 3]
    if rule != "login_burst":
        hits.append(add(1920, "login", *pair))
    if rule == "login_export":
        hits.append(add(1960, "export", *pair, size=9_100_000 + day * 200_000))
    label(hits, rule, "Account owner disputed this sequence in the simulated review.")
    if day in OFF_SCHEDULE:
        export = add(3040, "export", shared, "ops.rio", size=OFF_SCHEDULE[day])
        label([export], "large_export", "Unapproved standalone export by the operations role.")

    return sorted(rows, key=lambda row: (row["ts"], row["id"])), labels


def generate_week():
    """Replay independent shifts. Neither case windows nor labels cross midnight."""
    for day in range(7):
        yield generate_shift(day)
