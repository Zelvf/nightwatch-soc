"""Rebuild the synthetic Nightwatch exercise beside this script with Python 3.9+."""

import json
from pathlib import Path
from random import Random


def generate_demo():
    rng = Random(20261215)
    events = {}

    def record(second, service, source, actor, action, status, size):
        if not 0 <= second < 3600 or second in events:
            raise ValueError(f"Invalid or duplicate time offset: {second}")
        minute, sec = divmod(second, 60)
        events[second] = {
            "ts": f"2026-12-15T09:{minute:02}:{sec:02}Z",
            "service": service,
            "source": source,
            "actor": actor,
            "action": action,
            "status": status,
            "bytes": size,
        }

    def console(minute, sec, identity, action, status, size):
        actor, source = identity
        record(minute * 60 + sec, "console", source, actor, action, status, size)

    lee = ("ops.lee", "192.0.2.44")
    rao = ("admin.rao", "192.0.2.12")
    kim = ("ops.kim", "192.0.2.56")
    cole = ("ops.cole", "192.0.2.31")
    for index, identity in enumerate([lee, rao, kim, cole]):
        console(index + 1, 4, identity, "login", 200, 654)
    console(8, 17, lee, "export", 200, 218_000)
    console(12, 3, rao, "view", 200, 3_109)
    console(12, 12, rao, "export", 200, 8_400_000)
    console(12, 38, rao, "view", 200, 2_823)
    console(31, 35, lee, "view", 200, 4_001)
    console(56, 7, rao, "export", 200, 684_000)

    other_lee = ("ops.lee", "198.51.100.73")
    for minute, sec in [(29, 12), (29, 31), (29, 47), (30, 4),
                        (30, 19), (30, 37), (30, 53), (31, 8)]:
        console(minute, sec, other_lee, "login", 401, 91)
    console(31, 24, other_lee, "login", 200, 654)
    console(31, 41, other_lee, "view", 200, 3_762)
    console(32, 6, other_lee, "export", 200, 12_800_000)

    for minute in (43, 44, 45):
        for sec in (12, 42):
            console(minute, sec, ("ops.chen", "203.0.113.61"), "login", 401, 91)

    def callback(second, status):
        record(second, "webhook", "203.0.113.22", None, "webhook", status,
               18 if status == 200 else 76)

    callback(18 * 60 + 50, 200)
    for index in range(12):
        callback(19 * 60 + 40 + index * 8, 403)
    callback(21 * 60 + 26, 200)

    # Fill unused seconds with ordinary activity. Seeded choices keep IDs stable.
    def sample_times(count, start=0):
        available = [s for s in range(start, 3600) if s not in events]
        return sorted(rng.sample(available, count))

    for second in sample_times(32, start=5 * 60):
        actor, source = rng.choice([lee, rao, kim, cole])
        record(second, "console", source, actor, "view", 200, rng.randint(1800, 5200))
    for second in sample_times(40):
        source = rng.choice(["203.0.113.11", "203.0.113.17"])
        record(second, "webhook", source, None, "webhook", 200, 18)
    clients = ["198.51.100.10", "198.51.100.18", "198.51.100.45", "198.51.100.89"]
    for second in sample_times(100):
        record(second, "api", rng.choice(clients), None, "lookup", 200,
               rng.randint(320, 32_000))

    for index, second in enumerate(sorted(events), start=1):
        yield {"id": f"evt-{index:04}", **events[second]}


if __name__ == "__main__":
    destination = Path(__file__).with_name("demo.ndjson")
    with destination.open("w", encoding="utf-8", newline="\n") as stream:
        for event in generate_demo():
            stream.write(json.dumps(event, separators=(",", ":")) + "\n")
