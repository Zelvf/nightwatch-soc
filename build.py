"""Build a self-contained local exercise from a validated synthetic fixture."""

import argparse
import base64
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from detections import detect
from ingest import load_events

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixtures" / "demo.ndjson"
OUTPUT = ROOT / "Nightwatch.html"
ORDER = {"critical": 0, "high": 1, "medium": 2}


def make_shift(path):
    events = load_events(path)
    cases = sorted(detect(events), key=lambda c: (ORDER[c["severity"]], c["start"], c["id"]))
    ids = {e["id"] for e in events}
    seen = set()
    if len({c["id"] for c in cases}) != len(cases):
        raise ValueError("duplicate case id")
    for case in cases:
        for item in case["evidence"]:
            if item not in ids or item in seen:
                raise ValueError("unknown or repeated evidence id")
            seen.add(item)
    data = {"events": events, "cases": cases}
    # A note from a different shift or rule set must not appear in this one.
    data["version"] = sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:24]
    return data


def csp_hash(text):
    return "sha256-" + base64.b64encode(sha256(text.encode()).digest()).decode()


def render(shift):
    def read(name):
        return (ROOT / "ui" / name).read_text(encoding="utf-8")

    plan = json.loads((ROOT / "plan.json").read_text(encoding="utf-8"))
    payload = json.dumps({**shift, "days": plan}, ensure_ascii=True, separators=(",", ":"))
    payload = payload.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    style = read("style.css")
    script = read("compare.js") + "\n" + read("app.js")
    return (read("shell.html")
            .replace("@@JS_HASH@@", csp_hash(script))
            .replace("@@CSS_HASH@@", csp_hash(style))
            .replace("@@STYLE@@", style)
            .replace("@@SCRIPT@@", script)
            .replace("@@DATA@@", payload))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=FIXTURE, help="synthetic NDJSON file")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="standalone HTML destination")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".html" or args.input.resolve() == args.output.resolve():
        parser.error("choose an HTML destination separate from the input")
    try:
        shift = make_shift(args.input)
        page = render(shift)
        args.output.write_bytes(page.encode("utf-8"))
    except (OSError, ValueError) as error:
        parser.exit(1, f"Build failed: {error}\n")
    counts = Counter(c["severity"] for c in shift["cases"])
    print(f'{len(shift["events"])} events, {len(shift["cases"])} cases. '
          + ", ".join(f"{counts[key]} {key}" for key in ORDER))
    print(f"Saved {args.output}")


if __name__ == "__main__":
    main()
