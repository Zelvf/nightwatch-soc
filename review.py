"""Render a worked handoff for the original exercise, never for custom inputs."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ACTIONS = {"escalate": "Escalate", "hold": "Investigate further", "close": "Close"}
TITLES = {"login_export": "Export after repeated sign-in failures",
          "webhook_rejections": "Rejected callbacks", "large_export": "Large standalone export",
          "login_burst": "Repeated sign-in failures"}


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def attach_material(shift):
    shift["playbooks"] = read("playbooks.json")
    worked = read("fixtures/review.json")
    if shift["version"] != worked["version"]:
        return
    events = {e["id"]: e for e in shift["events"]}
    cases = {c["id"]: c for c in shift["cases"]}
    if set(worked["decisions"]) != set(cases):
        raise ValueError("worked review covers a different case set")
    for item in worked["decisions"].values():
        if item["action"] not in ACTIONS or not all(key in events for key in item["ids"]):
            raise ValueError("invalid decision or citation")
    drill = read("fixtures/tabletop.json")
    incident = cases[drill["case"]]
    for item in drill["links"]:
        event = events[item["id"]]
        if event["actor"] != incident["actor"] or event["status"] != 200:
            raise ValueError("tabletop event mismatch")
    for field, action in (("manifest", "export"), ("mfa", "login")):
        ids = {r["id"] for r in drill["links"] if r["request"] == drill[field]["request"]}
        if len(ids) != 1:
            raise ValueError("ambiguous tabletop request")
        event = events[ids.pop()]
        if event["action"] != action or event["id"] not in incident["evidence"]:
            raise ValueError("tabletop request does not match case")
        if field == "manifest" and event["bytes"] != drill[field]["bytes"]:
            raise ValueError("tabletop manifest size mismatch")
    drill["links"].sort(key=lambda item: events[item["id"]]["ts"])
    shift["worked"] = worked["decisions"]
    shift["tabletop"] = drill


def markdown(shift):
    if "worked" not in shift:
        raise ValueError("the worked report requires the original fixture")
    lines = [
        "# Nightwatch | Incident review and handoff", "",
        "**15 December 2026 · 09:00–09:59 UTC · Simulated shift · 213 events**", "",
        "## Decision for the service owner", "",
        "**Escalate the export for urgent verification.** Keep the incident open. "
        "The console returned 12.8 MB after an unusual sign-in. The logs do not establish "
        "whether the account owner approved the action or whether anyone received the data.", "",
        "The earlier address and the flagged one produced page views six seconds apart. "
        "The flagged address appeared only on ops.lee. The available hour contains no "
        "attempts involving another account from that address.", "",
        "## What the original records establish", "",
        "| Question | Finding | Evidence needed to resolve it |",
        "| --- | --- | --- |",
        "| Same device or session? | Unknown for all three event pairs. | Session and device audit references for the two sign-ins, views and export. |",
        "| Other accounts on 198.51.100.73? | None observed in 11 events. | A longer window to extend the finding beyond this hour. |",
        "| MFA completed or approved by the owner? | Unknown. HTTP 200 records login success only. | Identity-provider decision plus independent owner confirmation. |",
        "| Export contents and approval? | Only the response length of 12,800,000 bytes is recorded. | Manifest, permission record, job approval and destination receipt. |",
        "", "## Queue handoff", "",
    ]
    events = {e["id"]: e for e in shift["events"]}
    for case in shift["cases"]:
        item = shift["worked"][case["id"]]
        lines += [f'### {TITLES[case["rule"]]}', "",
                  f'**{ACTIONS[item["action"]]}** · {case["severity"].title()} · {case["id"]} · {item["owner"]}',
                  "", item["fact"], "", item["check"], "",
                  "| Event | UTC | Source | Action | HTTP | Response bytes |",
                  "| --- | --- | --- | --- | ---: | ---: |"]
        for key in item["ids"]:
            e = events[key]
            lines.append(f'| {key} | {e["ts"][11:19]} | {e["source"]} | {e["action"]} | {e["status"]} | {e["bytes"]:,} |')
        lines.append("")
    lines += ["## Decision boundary", "",
              "The initial decision was to investigate. The IP and account checks narrowed the "
              "scope but did not establish permission. The escalation above is a recommendation "
              "within the exercise. No account, message, callback or job was changed.", "",
              "This handoff excludes the optional fictional continuation. The four decisions are "
              "analyst assessments, separate from the detector's priority labels.", ""]
    return "\n".join(lines)


def main():
    from build import FIXTURE, make_shift
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="check the committed handoff")
    args = parser.parse_args()
    report = markdown(make_shift(FIXTURE))
    if args.check:
        if (ROOT / "docs" / "incident-review.md").read_text(encoding="utf-8") != report:
            parser.exit(1, "incident review out of date\n")
    else:
        print(report, end="")




def comparison_metrics(shift, profile=None):
    """Compare service totals without carrying development labels into the UI."""
    from detections import DEFAULT, detect
    from fixtures.week import generate_week

    def totals(rows, cases):
        return {"day": rows[0]["ts"][:10], "stats": {
            "Total events": len(rows),
            "Console actions": sum(r["service"] == "console" for r in rows),
            "API calls": sum(r["service"] == "api" for r in rows),
            "Webhook calls": sum(r["service"] == "webhook" for r in rows),
            "Rejected sign-ins": sum(r["action"] == "login" and r["status"] in (401, 403)
                                     for r in rows),
            "Successful exports": sum(r["action"] == "export" and 200 <= r["status"] < 300
                                      for r in rows),
            "Cases": len(cases),
        }}

    refs = [totals(rows, detect(rows, thresholds=profile or DEFAULT))
            for rows, _ in generate_week()]
    return refs + [totals(shift["events"], shift["cases"])]


if __name__ == "__main__":
    main()
