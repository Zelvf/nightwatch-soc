# Nightwatch engine notes

## Rebuild the exercise

Run these commands from the Nightwatch folder with Python 3.9 or later. The project uses only the standard library.

```sh
python3 fixtures/generate_demo.py  # Optional. Replaces fixtures/demo.ndjson.
python3 build.py                   # Replaces Nightwatch.html.
python3 -m unittest discover -s tests -v
open Nightwatch.html              # macOS
```

To experiment without changing the demo, copy the fixture once. Edit the copy and rerun the second command after each change.

```sh
cp -n fixtures/demo.ndjson fixtures/practice.ndjson
python3 build.py --input fixtures/practice.ndjson --output Practice.html
```

Edit the source in `ui/` and rebuild. The generated page embeds its data, script, styles and content security policy hashes.

## Event format

`ingest.py` reads one JSON object per line of UTF-8 text. Each object needs exactly these eight fields.

| Field | Accepted values |
| --- | --- |
| `id` | Unique, case-sensitive label matching `[A-Za-z0-9][A-Za-z0-9_.-]{0,47}` |
| `ts` | UTC calendar time in `YYYY-MM-DDTHH:MM:SSZ`, whole seconds only |
| `source` | Canonical IPv4 in `192.0.2.0/24`, `198.51.100.0/24` or `203.0.113.0/24` |
| `actor` | Fictional account label using the ID format, or JSON `null` |
| `service` | `console`, `webhook` or `api` |
| `action` | `login`, `view`, `export`, `webhook` or `lookup` |
| `status` | Integer HTTP status from 100 through 599 |
| `bytes` | Integer byte count from 0 through 9,007,199,254,740,991 |

Limits are 1–10,000 events, 4 MiB per file and 2,048 bytes per line including its line ending. A malformed row, blank line, duplicate key or repeated ID stops the build and identifies the line.

## How cases form

`detections.py` orders events by timestamp, then by ID as text. Zero-pad sequence numbers so same-second events sort as intended. All time and size boundaries are inclusive. Rejections mean HTTP 401 or 403. Success means HTTP 200–299.

| Rule | Severity | Trigger |
| --- | --- | --- |
| `login_burst` | Medium | Five rejected console logins in five minutes for one non-null actor and source. |
| `login_success` | High | Upgrade that case when the same pair logs in successfully within five minutes of the last rejection in the burst. |
| `login_export` | Critical | Attach each successful console export of at least 5,000,000 bytes (5 MB) by that pair within ten minutes of its latest qualifying login. Exports never restart the clock. |
| `large_export` | Medium | One case per successful console export of at least 5 MB without a matching login case. |
| `webhook_rejections` | High | Ten rejected `webhook` actions on the webhook service in two minutes from one source, regardless of actor. |

Rolling windows that share a qualifying event merge into a single burst. A successful console login ends that pair’s attempt sequence. Accepted webhooks leave the rejection count intact. Escalation preserves the case ID derived from the first evidence ID. The builder rejects missing or reused evidence IDs and orders cases by severity, start time and case ID.

## Interpretation and privacy

Shared addresses can group unrelated activity. Changing addresses, slow attempts, smaller exports and events split across files can escape correlation. API activity and anonymous logins never trigger rules. Review surrounding events before deciding what the evidence supports.

Use invented data throughout. Validation cannot detect real names or secrets inside valid labels. Anyone with the HTML can read every event. Decisions use browser storage when available and can disappear if storage is cleared. A change to the events or resulting cases gives the exercise a separate set of notes. Export your report before switching builds or closing a session-only tab.

## Compare IP addresses

Run `python3 context_ip.py` to inspect the highest-priority case. Pass `--case NW-473591D6F2AA` to select an ID or `--input fixtures/practice.ndjson` to choose a different exercise.

The result includes the case ID, account, flagged IP and a comparison object. Cases without a named console account return a null comparison.

| Field | Meaning |
| --- | --- |
| `prior_count` and `prior_ids` | Successful console events for this account strictly before the start of the case, including views and exports |
| `prior_sources` | Counts and first and last prior observations by IP, ordered by descending count then address |
| `seen_before` | Whether the flagged IP appears among those prior successes |
| `other_during` | IDs of successful actions on this account from different addresses within the case, including its start and end timestamps |

Zero prior events means insufficient history. The comparison never changes a rule or its severity. The browser calculates it on demand to avoid duplicating the entire history for every case. The Node tests check agreement with the Python CLI for all bundled cases.

Reports include source comparisons for reviewed console cases, separately from rule evidence. Each context list shows at most ten entries. Use the CLI for the full list. Work in one tab per exercise to avoid overwriting edits in another tab.
