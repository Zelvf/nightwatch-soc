"""End-to-end checks for device, session and account scope."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

import build
import context_ip
from trace_access import trace_cases


class TraceTests(unittest.TestCase):
    def test_original_shift_does_not_imply_an_identity(self):
        shift = build.make_shift(build.FIXTURE)
        first = shift["cases"][0]
        self.assertEqual(shift["reference_count"], 0)
        pairs = shift["traces"][first["id"]]
        self.assertEqual([(p["kind"], p["left"], p["right"], p["seconds"]) for p in pairs], [
            ("sign_ins", "evt-0003", "evt-0118", 1820),
            ("closest", "evt-0120", "evt-0121", 6),
            ("export", "evt-0118", "evt-0126", 42),
        ])
        self.assertTrue(all(p["device"] == p["session"] == "unknown" for p in pairs))
        self.assertEqual(shift["sources"][first["source"]]["total"], 11)
        self.assertEqual(len(first["evidence"]), 10)
        self.assertNotIn(shift["cases"][1]["id"], shift["traces"])
        self.assertEqual(shift["traces"][shift["cases"][-1]["id"]], [])

    def test_cli_and_ui_payload_agree(self):
        shift = build.make_shift(build.FIXTURE)
        for c in shift["cases"]:
            with redirect_stdout(StringIO()) as stream:
                context_ip.main(["--case", c["id"]])
            result = json.loads(stream.getvalue())
            self.assertEqual(result["device_and_session"], shift["traces"].get(c["id"]))
            self.assertEqual(result["source_activity"], shift["sources"][c["source"]])

    def test_pair_must_cross_flagged_address_and_exclude_other_accounts(self):
        demo = build.make_shift(build.FIXTURE)
        c = demo["cases"][0]
        view = next(e for e in demo["events"] if e["id"] == "evt-0120")
        extra = [
            dict(view, id="a", source="192.0.2.48"),
            dict(view, id="b", source=c["source"], actor="other"),
            dict(view, id="c", source=c["source"], status=403),
            dict(view, id="d", source=c["source"], service="api"),
        ]
        check = trace_cases(reversed(demo["events"] + extra), [c], {})
        self.assertEqual(check[c["id"]][1]["seconds"], 6)
        tie = dict(view, id="tie", source=c["source"])
        crossing = trace_cases(demo["events"] + [tie], [c], {})[c["id"]][1]
        self.assertEqual(crossing["seconds"], 0)
        self.assertEqual(crossing["session"], "unknown")

    def test_supplemental_labels_stay_out_of_the_page_and_separate_notes(self):
        # Separate miniature test shift. Do not assign identities to the demo.
        template = build.make_shift(build.FIXTURE)["events"][0]
        events = [
            dict(template, id=f"test-{i}", ts=f"2026-01-01T12:00:{i:02d}Z",
                 source="192.0.2.1", actor="fiction", service="console", action="login",
                 status=401 if i < 5 else 200)
            for i in range(6)
        ]
        events.append(dict(events[-1], id="test-6", ts="2026-01-01T12:00:06Z",
                           action="export", bytes=5_000_000))
        records = [
            {"event_id": "test-5", "device_ref": "dev-598", "session_ref": "sess-778"},
            {"event_id": "test-6", "device_ref": "dev-598", "session_ref": "sess-779"},
        ]
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory) / "test.ndjson"
            side = Path(directory) / "refs.ndjson"
            fixture.write_text("\n".join(map(json.dumps, events)), encoding="utf-8")
            side.write_text("\n".join(map(json.dumps, records)), encoding="utf-8")
            initial = build.make_shift(fixture)
            enriched = build.make_shift(fixture, side)
            self.assertNotEqual(initial["version"], enriched["version"])
            self.assertEqual(initial["cases"], enriched["cases"])
            pair, = enriched["traces"][enriched["cases"][0]["id"]]
            self.assertEqual((pair["device"], pair["session"]), ("same", "different"))
            page = build.render(enriched)
            for label in ("dev-598", "sess-778", "sess-779"):
                self.assertNotIn(label, page)
