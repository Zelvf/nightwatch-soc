"""Exercise the CLI in temporary databases, including failure and expiry paths."""

import calendar
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime
from io import StringIO
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import build
import replay
from ingest import load_events


def epoch(e):
    return {
        "event_id": e["id"],
        "timestamp_ms": calendar.timegm(datetime.fromisoformat(e["ts"][:-1]).timetuple()) * 1000,
        "app": e["service"], "client_ip": e["source"], "account": e["actor"],
        "operation": e["action"], "http_status": e["status"], "response_bytes": e["bytes"],
    }


class ReplayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root / "local" / "lab.sqlite"
        self.path = self.root / "source.ndjson"
        self.shift = build.make_shift(build.FIXTURE)
        self.case, self.second = [c["id"] for c in self.shift["cases"][:2]]
        self.note = {"action": "hold", "fact": "private marker", "check": "private next check",
                     "saved": "2026-12-16T01:02:03.004Z"}

    def command(self, *args, error=False):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                replay.main(["--db", str(self.db), *map(str, args)])
            except SystemExit as e:
                self.assertTrue(error, err.getvalue())
                self.assertEqual(e.code, 1)
                self.assertNotIn("private", err.getvalue())
                self.assertEqual(out.getvalue(), "")
                return err.getvalue()
        self.assertFalse(error)
        return json.loads(out.getvalue())

    def notes(self, entries):
        self.path.write_text(json.dumps({"version": self.shift["version"], "notes": entries}),
                             encoding="utf-8")
        return self.path

    def test_formats_deduplicate_and_replay_identically(self):
        rows = self.shift["events"]
        self.path.write_text("\n".join(json.dumps(epoch(e)) for e in reversed(rows)), encoding="utf-8")
        self.assertEqual(load_events(self.path, schema="epoch"), rows)
        result = self.command("import", "main", self.path, "--format", "epoch")
        self.assertEqual(result["version"], self.shift["version"])
        self.assertEqual(result["added"], 213)
        second = self.command("import", "main", build.FIXTURE)
        self.assertEqual(second["added"], 0)
        first, last = self.command("ledger")
        self.assertEqual(first["flags"], ["out_of_order"])
        self.assertEqual(last["flags"], [])
        self.assertEqual(first["expires"], last["expires"])
        target = self.root / "export.ndjson"
        self.command("export", "main", target)
        self.assertEqual(build.make_shift(target), self.shift)
        self.command("export", "main", target, error=True)
        self.assertEqual(load_events(target), rows)
        epoch_file = self.root / "epoch.ndjson"
        self.command("export", "main", epoch_file, "--format", "epoch")
        self.assertEqual(load_events(epoch_file, schema="epoch"), rows)
        if os.name == "posix":
            self.assertEqual(target.stat().st_mode & 0o077, 0)
            self.assertEqual(self.db.stat().st_mode & 0o077, 0)

    def test_noncanonical_or_private_epoch_rows_fail_closed(self):
        e = epoch(self.shift["events"][0])
        for raw in [
            json.dumps({**e, "secret": "private"}),
            json.dumps({**e, "client_ip": "10.0.0.1"}),
            '{"event_id":"private",' + json.dumps(e)[1:],
            *(json.dumps({**e, "timestamp_ms": value}) for value in
              (True, 2.0, 1797325200123, "private", 10 ** 60)),
        ]:
            self.path.write_text(raw + "\n", encoding="utf-8")
            error = self.command("import", "sample", self.path, "--format", "epoch", error=True)
            self.assertIn("line 1", error)
        self.assertEqual(self.command("ledger"), [])

    def test_quality_flags_and_immutable_name(self):
        self.command("import", "main", build.FIXTURE)
        self.path.write_text("\n".join(json.dumps(self.shift["events"][i]) for i in (0, -1)),
                             encoding="utf-8")
        self.command("import", "main", self.path, error=True)
        result = self.command("import", "short", self.path)
        self.assertIn("gap_over_5m", result["flags"])
        self.assertTrue(any(f.startswith("missing_") for f in result["flags"]))
        self.assertEqual(len(self.command("ledger")), 2)
        compare = self.command("compare", "main", "short")
        self.assertEqual(compare["change"]["total"], -211)
        self.assertEqual(compare["change"]["cases"], -4)

    def test_transaction_rolls_back_after_partial_sql_write(self):
        self.command("import", "one", build.FIXTURE)
        with replay.database(self.db) as db:
            db.execute("""CREATE TRIGGER interrupt BEFORE INSERT ON events WHEN NEW.id='evt-0108'
                          BEGIN SELECT RAISE(ABORT, 'private'); END""")
        self.command("import", "two", build.FIXTURE, error=True)
        with replay.database(self.db) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM events").fetchone()[0], 213)
            self.assertEqual(db.execute("SELECT count(*) FROM shifts").fetchone()[0], 1)
        self.assertEqual(len(self.command("ledger")), 1)

    def test_round_trip_history_and_redaction(self):
        self.command("import", "one", build.FIXTURE)
        self.command("import", "copy", build.FIXTURE)
        self.command("restore", "one", self.notes({self.case: self.note}))
        updated = {**self.note, "action": "escalate", "saved": "2026-12-16T03:04:05.016Z"}
        self.command("restore", "one", self.notes({self.case: updated}))
        self.assertEqual(self.command("restore", "one", self.path)["revisions_added"], 0)
        self.assertEqual(self.command("history", "one", self.case), [self.note, updated])
        latest, summary = self.root / "backup.json", self.root / "summary.json"
        self.command("backup", "one", latest)
        self.assertEqual(json.loads(latest.read_text()), json.loads(self.path.read_text()))
        self.command("restore", "copy", latest)
        self.assertEqual(self.command("history", "copy", self.case), [updated])
        self.command("backup", "one", summary, "--redact")
        self.assertEqual(json.loads(summary.read_text()), {"decisions": {self.case: "escalate"}})
        self.assertNotIn("private", summary.read_text())
        self.command("restore", "one", summary, error=True)

    def test_wrong_shift_stale_revision_conflict_and_invalid_notes(self):
        self.command("import", "main", build.FIXTURE)
        self.path.write_text(json.dumps(self.shift["events"][0]), encoding="utf-8")
        self.command("import", "small", self.path)
        self.command("restore", "small", self.notes({self.case: self.note}), error=True)
        self.command("restore", "main", self.path)
        for bad in ({"action": "other"}, {"fact": " "}, {"saved": "not-a-date"},
                    {"fact": "different text"}, {"fact": "x" * 801}, {"extra": "private"}):
            self.notes({self.second: self.note, self.case: {**self.note, **bad}})
            self.command("restore", "main", self.path, error=True)
        self.assertEqual(self.command("history", "main", self.second), [])
        self.command("restore", "main", self.notes({"unknown": self.note}), error=True)

    def test_expiry_only_removes_selected_due_exercise_after_apply(self):
        with patch.object(replay, "_utc", return_value="2001-01-01T00:00:00Z"):
            for name in ("expired", "keep"):
                self.command("import", name, build.FIXTURE)
                self.command("restore", name, self.notes({self.case: self.note}))
        self.command("import", "current", build.FIXTURE)
        self.assertFalse(self.command("expire", "current", "--apply")["removed"])
        self.assertFalse(self.command("expire", "expired")["removed"])
        self.assertEqual(len(self.command("ledger")), 3)
        self.assertTrue(self.command("expire", "expired", "--apply")["removed"])
        self.assertEqual(self.command("history", "keep", self.case), [self.note])
        with replay.database(self.db) as db:
            for table in ("shifts", "events", "imports", "decisions"):
                self.assertIsNone(db.execute(f"SELECT 1 FROM {table} WHERE name='expired'").fetchone())

    def test_unrelated_database_is_left_alone(self):
        self.db.parent.mkdir()
        connection = sqlite3.connect(self.db)
        connection.execute("CREATE TABLE unrelated (value TEXT)")
        connection.close()
        original = self.db.read_bytes()
        self.command("import", "main", build.FIXTURE, error=True)
        self.assertEqual(self.db.read_bytes(), original)
