"""Compare a flagged IP with the account's observed history in one shift.

Input timestamps are validated, fixed-width UTC strings. This descriptive
context never changes a case's severity or identifies the person at a device.
"""


def compare_sources(events, case):
    """Return prior successes and other-IP activity during a named console case.

    An empty history means the shift provides no baseline. A return value of
    None means that an account-level comparison does not apply to this case.
    """
    if case["service"] != "console" or not case["actor"]:
        return None

    history = [
        e for e in events
        if e["service"] == "console" and e["actor"] == case["actor"]
        and 200 <= e["status"] < 300 and e["ts"] <= case["end"]
    ]
    history.sort(key=lambda e: (e["ts"], e["id"]))
    sources = {}
    prior_ids = []
    other_during = []
    for event in history:
        ts, ip = event["ts"], event["source"]
        # A timestamp tie cannot establish that activity preceded the case.
        if ts < case["start"]:
            prior_ids.append(event["id"])
            if ip not in sources:
                sources[ip] = {"source": ip, "count": 0, "first": ts, "last": ts}
            sources[ip]["count"] += 1
            sources[ip]["last"] = ts
        elif ip != case["source"]:
            other_during.append(event["id"])

    return {
        "prior_count": len(prior_ids),
        "prior_sources": sorted(sources.values(), key=lambda s: (-s["count"], s["source"])),
        "seen_before": case["source"] in sources,
        "other_during": other_during,
        "prior_ids": prior_ids,
    }


def main(argv=None):
    """Print a reproducible comparison for one case from a simulated shift."""
    import argparse
    import json
    from pathlib import Path

    from build import make_shift

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--input", type=Path,
                        default=Path(__file__).resolve().parent / "fixtures" / "demo.ndjson",
                        help="synthetic NDJSON file (default: bundled demo)")
    parser.add_argument("--case", help="case ID (default: first case by priority)")
    parser.add_argument("--references", type=Path, help="optional synthetic event references (NDJSON)")
    args = parser.parse_args(argv)
    try:
        shift = make_shift(args.input, args.references)
        events = shift["events"]
    except (OSError, ValueError) as error:
        parser.error(str(error))
    cases = shift["cases"]
    if not cases:
        parser.error("no cases detected in this shift")
    case = next((c for c in cases if args.case is None or c["id"] == args.case), None)
    if case is None:
        parser.error("case ID not found in this shift")
    print(json.dumps({
        "case_id": case["id"],
        "actor": case["actor"],
        "source": case["source"],
        "comparison": compare_sources(events, case),
        "reference_count": shift["reference_count"],
        "device_and_session": shift["traces"].get(case["id"]),
        "source_activity": shift["sources"][case["source"]],
    }, indent=2))


if __name__ == "__main__":
    main()
