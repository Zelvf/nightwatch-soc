"""Transfer a synthetic shift's browser decisions into local SQLite history."""

from datetime import datetime
import json
import os
from pathlib import Path
import re

from ingest import MAX_FILE_BYTES


def write_new(path, text):
    """Create a private file without replacing an existing destination."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(text)


def _distinct(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError("duplicate JSON key")
        obj[k] = v
    return obj


def _valid(note):
    if not isinstance(note, dict) or set(note) != {"action", "saved", "fact", "check"}:
        return False
    if note["action"] not in ("escalate", "hold", "close"):
        return False
    for key in ("fact", "check"):
        text = note[key]
        if not isinstance(text, str) or not text.strip() or len(text) > 800:
            return False
        try:
            if len(text.encode("utf-16-le")) > 1600:  # Match browser maxlength.
                return False
        except UnicodeEncodeError:
            return False
    ts = note["saved"]
    if not isinstance(ts, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z", ts
    ):
        return False
    try:
        datetime.fromisoformat(ts[:-1])
    except ValueError:
        return False
    return True


def restore(db, shift, source):
    """Append new per-case revisions, checking the whole backup before writing."""
    with Path(source).open("rb") as stream:
        raw = stream.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise ValueError("decision backup exceeds size limit")
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_distinct)
    except (ValueError, RecursionError):
        raise ValueError("invalid decision JSON or duplicate key") from None
    if not isinstance(obj, dict) or set(obj) != {"version", "notes"} or not isinstance(obj["notes"], dict):
        raise ValueError("expected a full decision backup")
    if obj["version"] != shift["version"]:
        raise ValueError("exercise version mismatch")
    eligible = set(json.loads(shift["case_ids"]))
    rows = []
    for case, note in obj["notes"].items():
        if case not in eligible or not _valid(note):
            raise ValueError("unknown case or invalid decision")
        key = (shift["name"], case, note["saved"])
        old = db.execute("SELECT data FROM decisions WHERE name=? AND case_id=? AND saved=?", key).fetchone()
        if old:
            if json.loads(old[0]) != note:
                raise ValueError("decision conflicts with existing revision")
        else:
            rows.append((*key, json.dumps(note, sort_keys=True, ensure_ascii=False)))
    db.executemany("INSERT INTO decisions VALUES(?,?,?,?)", rows)
    return len(rows)


def history(db, shift, case):
    if case not in json.loads(shift["case_ids"]):
        raise ValueError("unknown case")
    rows = db.execute("SELECT data FROM decisions WHERE name=? AND case_id=? ORDER BY saved",
                      (shift["name"], case))
    return [json.loads(row[0]) for row in rows]


def backup(db, shift, output, redact=False):
    latest = db.execute("""
        SELECT d.case_id, d.data FROM decisions d
        JOIN (SELECT name, case_id, MAX(saved) AS saved FROM decisions
              WHERE name=? GROUP BY name, case_id) USING(name, case_id, saved)
        ORDER BY d.case_id""", (shift["name"],))
    notes = {case: json.loads(data) for case, data in latest}
    if redact:
        obj = {"decisions": {case: note["action"] for case, note in notes.items()}}
    else:
        obj = {"version": shift["version"], "notes": notes}
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n"
    if len(text.encode("utf-8")) > MAX_FILE_BYTES:
        raise ValueError("decision backup exceeds size limit")
    write_new(output, text)
