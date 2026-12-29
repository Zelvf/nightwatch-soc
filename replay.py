"""Replay synthetic logs and manage local exercise history in SQLite."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import sqlite3

from build import assemble_shift
from ingest import epoch_row, read_events
from case_store import backup, history, restore, write_new


_SCHEMA = """
CREATE TABLE shifts(
    name TEXT PRIMARY KEY, version TEXT NOT NULL, expires TEXT NOT NULL,
    counts TEXT NOT NULL, case_ids TEXT NOT NULL
);
CREATE TABLE events(
    name TEXT REFERENCES shifts ON DELETE CASCADE, id TEXT, ts TEXT, data TEXT,
    PRIMARY KEY(name, id)
);
CREATE TABLE imports(
    name TEXT REFERENCES shifts ON DELETE CASCADE, recorded TEXT, schema TEXT,
    first_ts TEXT, last_ts TEXT, total INTEGER, added INTEGER, flags TEXT
);
CREATE TABLE decisions(
    name TEXT REFERENCES shifts ON DELETE CASCADE, case_id TEXT, saved TEXT,
    data TEXT NOT NULL, PRIMARY KEY(name, case_id, saved)
);
PRAGMA application_id=1314343985;
"""


@contextmanager
def database(path, *, create=False):
    """Create only for import and never initialize an unrelated file."""
    path = Path(path)
    fresh = False
    if create:
        path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        try:
            os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
            fresh = True
        except FileExistsError:
            pass
    if not path.is_file() or path.is_symlink():
        raise ValueError("use a local database file, created by the import command")
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA secure_delete=ON")
        if fresh:
            db.executescript("BEGIN;\n" + _SCHEMA + "\nCOMMIT;")
        if db.execute("PRAGMA application_id").fetchone()[0] != 1314343985:
            raise ValueError("unrecognized database")
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def _utc(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _get(db, name):
    shift = db.execute("SELECT * FROM shifts WHERE name=?", (name,)).fetchone()
    if shift is None:
        raise ValueError("unknown exercise")
    return shift


def import_shift(db, name, source, schema="canonical", keep_days=30):
    """An exercise name pins one complete snapshot. Repeat imports are audited."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,47}", name):
        raise ValueError("invalid exercise label")
    if not 1 <= keep_days <= 3650:
        raise ValueError("keep-days must be between 1 and 3650")
    rows = read_events(source, schema=schema)
    flags = []
    if any(a["ts"] > b["ts"] for a, b in zip(rows, rows[1:])):
        flags.append("out_of_order")
    rows.sort(key=lambda e: (e["ts"], e["id"]))
    times = [datetime.fromisoformat(row["ts"][:-1]) for row in rows]
    if any(b - a > timedelta(minutes=5) for a, b in zip(times, times[1:])):
        flags.append("gap_over_5m")
    counts = {s: 0 for s in ("console", "webhook", "api")}
    for event in rows:
        counts[event["service"]] += 1
    flags.extend("missing_" + key for key, n in counts.items() if not n)
    shift = assemble_shift(rows)
    counts.update(total=len(rows), cases=len(shift["cases"]))
    now = datetime.now(timezone.utc)
    previous = db.execute("SELECT version FROM shifts WHERE name=?", (name,)).fetchone()
    if previous and previous["version"] != shift["version"]:
        raise ValueError("exercise already contains a different snapshot, use a new label")
    if not previous:
        db.execute("INSERT INTO shifts VALUES(?,?,?,?,?)", (
            name, shift["version"], _utc(now + timedelta(days=keep_days)), json.dumps(counts),
            json.dumps([case["id"] for case in shift["cases"]]),
        ))
        db.executemany("INSERT INTO events VALUES(?,?,?,?)", (
            (name, e["id"], e["ts"], json.dumps(e, sort_keys=True, separators=(",", ":")))
            for e in rows
        ))
    added = 0 if previous else len(rows)
    db.execute("INSERT INTO imports VALUES(?,?,?,?,?,?,?,?)",
               (name, _utc(now), schema, rows[0]["ts"], rows[-1]["ts"],
                len(rows), added, json.dumps(flags)))
    return dict(name=name, version=shift["version"], added=added, counts=counts, flags=flags)


def ledger(db):
    records = db.execute("""SELECT i.*, s.version, s.expires FROM imports i
                            JOIN shifts s USING(name) ORDER BY i.rowid""")
    return [{**dict(row), "flags": json.loads(row["flags"])} for row in records]


def compare(db, left, right):
    before, after = [json.loads(_get(db, key)["counts"]) for key in (left, right)]
    return {"left": before, "right": after,
            "change": {key: after[key] - n for key, n in before.items()}}


def export(db, name, output, schema="canonical"):
    _get(db, name)
    rows = db.execute("SELECT data FROM events WHERE name=? ORDER BY ts,id", (name,))
    lines = (row[0] for row in rows)
    if schema == "epoch":
        lines = (json.dumps(epoch_row(json.loads(line)), separators=(",", ":")) for line in lines)
    write_new(output, "".join(line + "\n" for line in lines))


def expire(db, name, apply=False):
    """Preview a single exercise's expiry by default. Related rows cascade."""
    expires = _get(db, name)["expires"]
    due = expires <= _utc(datetime.now(timezone.utc))
    if apply and due:
        db.execute("DELETE FROM shifts WHERE name=?", (name,))
    return {"name": name, "expires": expires, "due": due, "removed": apply and due}


def _run(db, args):
    if args.command == "ledger":
        return ledger(db)
    name = args.name
    if args.command == "import":
        return import_shift(db, name, args.source, args.format, args.keep_days)
    if args.command == "compare":
        return compare(db, name, args.right)
    if args.command == "expire":
        return expire(db, name, args.apply)
    shift = _get(db, name)
    if args.command == "restore":
        return {"revisions_added": restore(db, shift, args.source)}
    if args.command == "history":
        return history(db, shift, args.case_id)
    if args.command == "backup":
        backup(db, shift, args.output, args.redact)
    else:
        export(db, name, args.output, args.format)
    return {"written": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("local/lab.sqlite"),
                        help="SQLite file (default local/lab.sqlite)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ledger", help="list successful imports and quality flags")

    def command(name, description):
        sub = commands.add_parser(name, help=description)
        sub.add_argument("name", help="exercise label")
        return sub

    ingest = command("import", "store an immutable shift from synthetic NDJSON")
    ingest.add_argument("source")
    ingest.add_argument("--format", choices=("canonical", "epoch"), default="canonical")
    ingest.add_argument("--keep-days", type=int, default=30, help="first import only")
    export_cmd = command("export", "write sorted NDJSON to a new file")
    export_cmd.add_argument("output")
    export_cmd.add_argument("--format", choices=("canonical", "epoch"), default="canonical")
    command("compare", "compare shift counts and changes").add_argument("right")
    command("restore", "append decisions from a matching JSON backup").add_argument("source")
    command("history", "show one case's revisions, including note text").add_argument("case_id")
    save = command("backup", "write the latest decisions to a new JSON file")
    save.add_argument("output")
    save.add_argument("--redact", action="store_true", help="omit free text, write summary only")
    command("expire", "preview expiry of one exercise").add_argument(
        "--apply", action="store_true", help="delete only if this exercise is due")
    args = parser.parse_args(argv)
    try:
        with database(args.db, create=args.command == "import") as db:
            result = _run(db, args)
    except ValueError as error:
        parser.exit(1, f"Replay failed: {error}\n")
    except (OSError, sqlite3.Error) as error:
        parser.exit(1, f"Replay failed: {type(error).__name__}. Check files and permissions.\n")
    print(json.dumps(result, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
