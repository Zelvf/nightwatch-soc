import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ingest


EVENT = {
    "id": "evt-0001",
    "ts": "2026-12-15T09:00:00Z",
    "service": "console",
    "source": "192.0.2.44",
    "actor": "ops.lee",
    "action": "login",
    "status": 200,
    "bytes": 0,
}


def row(**changes):
    return json.dumps({**EVENT, **changes}).encode("utf-8")


class IngestTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.ndjson"

    def read(self, raw):
        self.path.write_bytes(raw)
        return ingest.load_events(self.path)

    def test_sorts_by_time_then_id_and_accepts_all_documentation_ranges(self):
        rows = [
            row(id="a", ts="2026-12-15T09:00:01Z"),
            row(id="b", source="198.51.100.22", service="api", action="lookup"),
            row(id="A", source="203.0.113.15", service="webhook", action="webhook", actor=None),
        ]
        actual = self.read(b"\r\n".join(rows))
        self.assertEqual(actual, [json.loads(r) for r in reversed(rows)])

    def test_valid_numeric_and_label_boundaries(self):
        data = row(id="A" * 48, actor="a_b.c-d", status=599, bytes=2**53 - 1)
        self.assertEqual(self.read(data + b"\n" + row(status=100))[0], json.loads(data))

    def test_rejects_malformed_lines_without_echoing_values(self):
        missing = json.dumps({k: v for k, v in EVENT.items() if k != "actor"}).encode()
        for raw in (
            b"\n", b"[]", b"null", b"unquoted-private", b"\xff", b"\xef\xbb\xbf" + row(),
            missing, row(private="private"), b'{"id":"private",' + row()[1:],
            row(id="evt-0001", actor="private"), b"[" * 1020 + b"]" * 1020,
        ):
            with self.subTest(raw=raw[:30]):
                with self.assertRaisesRegex(ValueError, "^line 2: ") as caught:
                    self.read(row() + b"\n" + raw)
                self.assertNotIn("private", str(caught.exception))
        with self.assertRaisesRegex(ValueError, "^line 1: empty"):
            self.read(b"")

    def test_invalid_field_values(self):
        invalid = {
            "id": ["", "bad id", "_bad", "X" * 49, None, 2],
            "actor": ["", "ops@corp", "<script>", "ops\n", "é", [], 7],
            "ts": [
                None, "2026-02-29T09:00:00Z", "2026-12-15T09:00:00+00:00",
                "2026-12-15T24:00:00Z", "2026-12-15T09:00:00.500Z",
            ],
            "source": ["192.0.3.1", "10.0.0.1", "192.0.2.001", "2001:db8::1", 0, None],
            "service": ["mail", {}, None],
            "action": ["sign_in", [], None],
            "status": [99, 600, "200", None, 200.0, False],
            "bytes": [-1, 2**53, 1.0, True, "0", None, float("nan")],
        }
        for field, values in invalid.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    with self.assertRaisesRegex(ValueError, "^line 1: "):
                        self.read(row(**{field: value}))

    def test_rejects_duplicate_id_even_when_other_fields_differ(self):
        with self.assertRaisesRegex(ValueError, "^line 2: duplicate event id"):
            self.read(row() + b"\n" + row(status=401))

    def test_enforces_byte_and_record_limits(self):
        full = row().ljust(ingest.MAX_LINE_BYTES - 1) + b"\n"
        self.assertEqual(self.read(full), [EVENT])
        with self.assertRaisesRegex(ValueError, "^line 1: event line too long"):
            self.read(b" " + full)
        data = row() + b"\n" + row(id="b")
        with patch.object(ingest, "MAX_FILE_BYTES", len(data) - 1):
            with self.assertRaisesRegex(ValueError, "^line 2: file too large"):
                self.read(data)
        with patch.object(ingest, "MAX_RECORDS", 1):
            with self.assertRaisesRegex(ValueError, "^line 2: too many events"):
                self.read(data)


if __name__ == "__main__":
    unittest.main()
