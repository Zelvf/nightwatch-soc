"""Read optional synthetic references and compare two recorded events."""

import json
import re
from pathlib import Path

from ingest import MAX_FILE_BYTES, MAX_LINE_BYTES, MAX_RECORDS

_FIELDS = {"event_id", "device_ref", "session_ref"}
_PATTERNS = {
    "device_ref": re.compile(r"dev-[0-9]{1,8}"),
    "session_ref": re.compile(r"sess-[0-9]{1,8}"),
}


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def load_references(path, events):
    """Join an optional NDJSON file to validated successful console events.

    The reference file belongs to a single shift. Missing rows or fields set
    to null supply no evidence. A malformed file fails the entire import.
    """
    if path is None:
        return {}
    eligible = {
        event["id"] for event in events
        if event["service"] == "console" and event["actor"] and 200 <= event["status"] < 300
    }
    refs = {}
    total = 0
    with Path(path).open("rb") as stream:
        while line := stream.readline(MAX_LINE_BYTES + 1):
            number = len(refs) + 1
            total += len(line)
            if number > MAX_RECORDS:
                raise ValueError(f"line {number}: too many references")
            if len(line) > MAX_LINE_BYTES:
                raise ValueError(f"line {number}: reference line too long")
            if total > MAX_FILE_BYTES:
                raise ValueError(f"line {number}: file too large")
            try:
                row = json.loads(line.decode("utf-8"), object_pairs_hook=_unique_object)
            except (ValueError, RecursionError):
                raise ValueError(f"line {number}: invalid UTF-8 JSON or duplicate key") from None
            if not isinstance(row, dict) or row.keys() != _FIELDS:
                raise ValueError(f"line {number}: expected exactly the three reference fields")
            event_id = row.pop("event_id")
            if not isinstance(event_id, str) or event_id not in eligible:
                raise ValueError(f"line {number}: expected a named successful console event")
            if event_id in refs:
                raise ValueError(f"line {number}: duplicate event ID")
            if row["device_ref"] is None and row["session_ref"] is None:
                raise ValueError(f"line {number}: missing both references")
            for field, pattern in _PATTERNS.items():
                value = row[field]
                if value is not None and (not isinstance(value, str) or not pattern.fullmatch(value)):
                    raise ValueError(f"line {number}: invalid synthetic {field}")
            refs[event_id] = row
    if not refs:
        raise ValueError("line 1: empty reference file")
    return refs


def compare_pair(refs, left_id, right_id):
    """Compare the supplied labels independently, without inferring identity."""
    result = {}
    for key in ("device", "session"):
        field = key + "_ref"
        left = refs.get(left_id, {}).get(field)
        right = refs.get(right_id, {}).get(field)
        if left is None or right is None:
            result[key] = "unknown"
        else:
            result[key] = "same" if left == right else "different"
    return result
