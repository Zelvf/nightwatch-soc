# Local replay and case history

Nightwatch can store synthetic shifts in a local SQLite database. The browser stays offline and exchanges decisions with the database through JSON files. Python's standard library handles the import, validation and storage.

## Replay the same shift in two formats

Run these commands from the repository root. The first import creates `local/lab.sqlite`. To choose a different file, supply `--db PATH` before the subcommand.

```sh
python3 replay.py import morning fixtures/demo.ndjson --keep-days 30
python3 replay.py export morning local/epoch.ndjson --format epoch
python3 replay.py import morning local/epoch.ndjson --format epoch
python3 replay.py ledger
python3 replay.py export morning local/sorted.ndjson
python3 build.py --input local/sorted.ndjson --output local/Practice.html
```

The two ledger entries should show **213 rows added, then zero**. Both imports leave the same 213 events and four cases. Export commands require a new file name each time. An exercise label names one complete snapshot. To compare a corrected or later shift, import it under another label and run `python3 replay.py compare morning later`. The change column is the second shift minus the first, including event counts by service and total cases.

### Field mapping

Both formats use one UTF-8 JSON object per line. The epoch feed uses integer Unix milliseconds aligned to whole seconds. The importer rejects fractional seconds to preserve the timing used by the rules.

| Canonical | Epoch |
| --- | --- |
| `id` | `event_id` |
| `ts` | `timestamp_ms` |
| `service` | `app` |
| `source` | `client_ip` |
| `actor` | `account` |
| `action` | `operation` |
| `status` | `http_status` |
| `bytes` | `response_bytes` |

The [same bounds and validation rules](../ENGINE.md#event-format) apply after mapping. Unknown fields, duplicate keys, repeated event IDs within one file and malformed values reject the whole import. The transaction also rolls back if writing to SQLite fails. Error messages omit the source record. Use only fictional data, including exercise names and notes.

### Reading the ledger

Each successful import records its exercise label, normalized version, source format, UTC import time, event interval, total count, added count, expiry and quality flags. Replays cannot extend retention or replace earlier evidence. Counts alone cannot prove completeness.

| Flag | Meaning | Review action |
| --- | --- | --- |
| `out_of_order` | An input timestamp moved backward. | Review the source clock. Replay sorts by UTC time and event ID. |
| `gap_over_5m` | Adjacent records across the shift are more than five minutes apart. | Check coverage before treating quiet periods as evidence. |
| `missing_console`, `missing_api`, `missing_webhook` | One of the three simulated services has no events. | Limit findings to the services represented. |

## Save, restore and share decisions

Export a full JSON decision backup from the matching browser exercise and place it at `local/notes.json`. Use the default exercise without supplemental identity references or custom rules for this example. SQLite compares the exact browser version before accepting any notes.

```sh
python3 replay.py restore morning local/notes.json
python3 replay.py history morning NW-473591D6F2AA
python3 replay.py backup morning local/latest.json
python3 replay.py backup morning local/summary.json --redact
```

- **Full backup** contains the latest decision per case in the browser's `version` and `notes` format. Each decision has an action, supporting fact, next check and UTC save time. Restore accepts at most 4 MiB. Each free-text field has an 800 UTF-16 unit limit.
- **History** stores the revisions imported from successive backups. An exact replay adds no revisions. An older decision stays in history while the newest timestamp wins. A conflicting revision at the same timestamp, another exercise version or an unrecognized case rejects the whole backup.
- **Redacted summary** includes only case IDs and actions. It omits note text, exercise version, event details and timestamps. It cannot be restored as a full backup.

Keep full backups, the database and exports private. Files newly created by the replay CLI use owner-only permissions on POSIX systems. SQLite and exports are unencrypted. The `local/` directory is excluded from Git.

## Expiry

The first import sets a deadline measured from import time. The default is 30 days, configurable from 1 to 3,650 days. Run `python3 replay.py expire morning` for a read-only preview. Adding `--apply` permanently removes only the named exercise if its deadline has passed. This includes that exercise's stored events, ledger rows and decisions. No cleanup runs automatically. Browser storage, backups, downloaded reports and original source files have their own lifecycles.

Run `python3 -m unittest discover -s tests -p test_replay.py -v` to check replay, transaction rollback, backup and expiry in temporary databases.
