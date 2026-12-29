"""Checks for synthetic device and session references."""

from io import BytesIO
import json
import unittest
from unittest.mock import patch

import identity


def event(label, **changes):
    return {"id": label, "service": "console", "actor": "test.user", "status": 200, **changes}


EVENTS = [event("a"), event("b", status=299), event("c")]
UNKNOWN = {"device": "unknown", "session": "unknown"}


def row(label, **changes):
    values = {"event_id": label, "device_ref": "dev-01", "session_ref": "sess-2", **changes}
    return json.dumps(values).encode("utf-8")


def read(raw, events=EVENTS):
    with patch.object(identity.Path, "open", return_value=BytesIO(raw)):
        return identity.load_references("references.ndjson", events)


class IdentityTests(unittest.TestCase):
    def test_absent_file_and_unsupplied_events_stay_unknown(self):
        self.assertEqual(identity.load_references(None, EVENTS), {})
        self.assertEqual(identity.compare_pair({}, "a", "b"), UNKNOWN)
        refs = read(row("a"))
        self.assertEqual(identity.compare_pair(refs, "a", "b"), UNKNOWN)
        self.assertEqual(identity.compare_pair(refs, "b", "c"), UNKNOWN)

    def test_device_and_session_are_independent(self):
        refs = read(b"\r\n".join([
            row("a"), row("b", session_ref="sess-12345678"), row("c", device_ref="dev-1"),
        ]))
        self.assertEqual(identity.compare_pair(refs, "a", "b"),
                         {"device": "same", "session": "different"})
        self.assertEqual(identity.compare_pair(refs, "a", "c"),
                         {"device": "different", "session": "same"})

    def test_missing_either_label_discards_only_that_comparison(self):
        refs = read(b"\n".join([
            row("a"), row("b", session_ref=None), row("c", device_ref=None),
        ]))
        self.assertEqual(identity.compare_pair(refs, "a", "b"),
                         {"device": "same", "session": "unknown"})
        self.assertEqual(identity.compare_pair(refs, "c", "a"),
                         {"device": "unknown", "session": "same"})
        self.assertEqual(identity.compare_pair(refs, "b", "c"), UNKNOWN)

    def test_require_successful_named_console_event(self):
        for changes in ({"status": 199}, {"status": 300}, {"status": 401},
                        {"actor": None}, {"service": "api"}, {"id": "other"}):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "^line 1: "):
                read(row("a"), [event("a", **changes)])

    def test_reject_duplicate_or_invalid_fields_without_echoing_input(self):
        for raw in [
            row("a"), row("private"), row(["private"]), row("b", private="private"),
            b'{"event_id":"private",' + row("b")[1:], b'{"event_id":"b","device_ref":"dev-1"}',
            b"\n", b"null", b"[]", b"\xff", b"\xef\xbb\xbf" + row("b"), b"[" * 1020 + b"]" * 1020,
            row("b", device_ref=None, session_ref=None),
            row("b", device_ref="dev-123456789"), row("b", device_ref="dev-1\n"),
            row("b", session_ref="sess-"), row("b", session_ref="dev-1"),
            row("b", device_ref="dev-١"), row("b", session_ref=True),
            row("b", device_ref=["private"]), row("b", session_ref="private"),
        ]:
            with self.assertRaisesRegex(ValueError, "^line 2: ") as error:
                read(row("a") + b"\n" + raw)
            self.assertNotIn("private", str(error.exception))
        with self.assertRaisesRegex(ValueError, "^line 1: empty"):
            read(b"")

    def test_size_and_record_limits(self):
        full = row("a").ljust(identity.MAX_LINE_BYTES - 1) + b"\n"
        self.assertEqual(set(read(full)), {"a"})
        with self.assertRaisesRegex(ValueError, "^line 1: reference line too long"):
            read(b" " + full)
        data = row("a") + b"\n" + row("b")
        with patch.object(identity, "MAX_FILE_BYTES", len(data) - 1):
            with self.assertRaisesRegex(ValueError, "^line 2: file too large"):
                read(data)
        with patch.object(identity, "MAX_RECORDS", 1):
            with self.assertRaisesRegex(ValueError, "^line 2: too many"):
                read(data)
