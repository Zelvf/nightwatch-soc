"""Read bounded, synthetic Nightwatch event fixtures. No network or data repair."""

import json
import re
from datetime import datetime, timedelta
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path

MAX_RECORDS = 10_000
MAX_LINE_BYTES = 2_048  # Includes a trailing LF or CRLF, if present.
MAX_FILE_BYTES = 4 * 1024 * 1024

_FIELDS = {"id", "ts", "service", "source", "actor", "action", "status", "bytes"}
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,47}")
_UTC = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]Z"
)
_TEST_NETS = tuple(
    IPv4Network(network)
    for network in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")
)


class _InvalidEvent(ValueError):
    """A safe reason for rejection, with no content copied from the input."""


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise _InvalidEvent("duplicate JSON key")
        result[key] = value
    return result


# The second training feed labels Unix milliseconds as timestamp_ms. Reject
# subsecond values so source order and inclusive rule boundaries stay exact.
_EPOCH_MAPPING = {
    "event_id": "id", "timestamp_ms": "ts", "app": "service", "client_ip": "source",
    "account": "actor", "operation": "action", "http_status": "status", "response_bytes": "bytes",
}


def _from_epoch(row):
    if not isinstance(row, dict) or row.keys() != _EPOCH_MAPPING.keys():
        raise _InvalidEvent("expected exactly the eight epoch fields")
    event = {name: row[key] for key, name in _EPOCH_MAPPING.items()}
    ms = event["ts"]
    if type(ms) is not int or ms % 1000:
        raise _InvalidEvent("expected integer Unix milliseconds aligned to a second")
    try:
        instant = datetime(1970, 1, 1) + timedelta(seconds=ms // 1000)
    except OverflowError:
        raise _InvalidEvent("timestamp outside calendar range") from None
    event["ts"] = instant.isoformat() + "Z"
    return event


def epoch_row(event):
    """Convert one validated event to the second training feed without rounding."""
    row = {key: event[name] for key, name in _EPOCH_MAPPING.items()}
    delta = datetime.fromisoformat(event["ts"][:-1]) - datetime(1970, 1, 1)
    row["timestamp_ms"] = (delta.days * 86400 + delta.seconds) * 1000
    return row


def _parse(line: bytes, schema="canonical") -> dict:
    try:
        event = json.loads(line.decode("utf-8"), object_pairs_hook=_unique_object)
    except _InvalidEvent:
        raise
    except UnicodeDecodeError:
        raise _InvalidEvent("invalid UTF-8") from None
    except (ValueError, RecursionError):
        raise _InvalidEvent("invalid JSON") from None

    if schema == "epoch":
        event = _from_epoch(event)
    if not isinstance(event, dict) or event.keys() != _FIELDS:
        raise _InvalidEvent("expected exactly the eight event fields")
    for key in ("id", "actor"):
        value = event[key]
        if key == "actor" and value is None:
            continue
        if not isinstance(value, str) or not _LABEL.fullmatch(value):
            raise _InvalidEvent(f"invalid {key}")

    ts = event["ts"]
    if not isinstance(ts, str) or not _UTC.fullmatch(ts):
        raise _InvalidEvent("expected UTC timestamp YYYY-MM-DDTHH:MM:SSZ")
    try:
        datetime.fromisoformat(ts[:-1])
    except ValueError:
        raise _InvalidEvent("invalid calendar date or time") from None

    source = event["source"]
    if not isinstance(source, str):
        raise _InvalidEvent("expected an IPv4 source")
    try:
        address = IPv4Address(source)
    except ValueError:
        raise _InvalidEvent("invalid IPv4 source") from None
    if str(address) != source or not any(address in net for net in _TEST_NETS):
        raise _InvalidEvent("expected an RFC 5737 documentation address")

    if event["service"] not in ("console", "webhook", "api"):
        raise _InvalidEvent("invalid service")
    if event["action"] not in ("login", "view", "export", "webhook", "lookup"):
        raise _InvalidEvent("invalid action")
    # JSON booleans become Python bools, which otherwise pass isinstance(..., int).
    if type(event["status"]) is not int or not 100 <= event["status"] <= 599:
        raise _InvalidEvent("expected an integer HTTP status from 100 to 599")
    if type(event["bytes"]) is not int or not 0 <= event["bytes"] <= 2**53 - 1:
        raise _InvalidEvent("expected a nonnegative safe integer for bytes")
    return event


def read_events(path, *, schema="canonical") -> list[dict]:
    """Validate an entire file, retaining source order for replay diagnostics."""
    if schema not in ("canonical", "epoch"):
        raise ValueError("unknown input schema")
    events = []
    seen = set()
    total = 0
    with Path(path).open("rb") as stream:
        while line := stream.readline(MAX_LINE_BYTES + 1):
            number = len(events) + 1
            total += len(line)
            if number > MAX_RECORDS:
                raise ValueError(f"line {number}: too many events")
            if len(line) > MAX_LINE_BYTES:
                raise ValueError(f"line {number}: event line too long")
            if total > MAX_FILE_BYTES:
                raise ValueError(f"line {number}: file too large")
            try:
                event = _parse(line, schema)
            except _InvalidEvent as error:
                raise ValueError(f"line {number}: {error}") from None
            if event["id"] in seen:
                raise ValueError(f"line {number}: duplicate event id")
            seen.add(event["id"])
            events.append(event)
    if not events:
        raise ValueError("line 1: empty event file")
    return events


def load_events(path, *, schema="canonical") -> list[dict]:
    """Load a UTF-8 NDJSON file in (ts, id) order or fail the entire import."""
    return sorted(read_events(path, schema=schema), key=lambda event: (event["ts"], event["id"]))
