# Scope and verification

Nightwatch is a local incident investigation exercise. One analyst reviews synthetic console, webhook and API activity, traces decisions to the original records and transfers a case handoff. It has no telemetry collector, production response capability, live accounts or outgoing alert channel. The ten-day plan estimates effort for one practitioner. It is not a timesheet.

| Plan milestone | Delivered capability | How to verify |
| --- | --- | --- |
| 1 · Triage | Four decisions, owners and unresolved evidence | [Incident handoff](incident-review.md) and `python3 review.py --check` |
| 2 · Normalize | Canonical UTC and Unix millisecond feeds with strict field validation | [Field mapping](replay.md#field-mapping) |
| 3 · Replay | Transactional SQLite imports, deduplication, quality flags and shift ledger | Run the two imports in the [replay guide](replay.md) |
| 4 · Baseline | Seven independent reference hours covering routine traffic, maintenance and approved reporting jobs | [Role and service baselines](benchmark.md#observed-workload) |
| 5 · Tune | Three predeclared profiles and a frozen selection based on development data | `python3 evaluation.py` |
| 6 · Trace | Case history, IP comparisons, pairwise device and session evidence, request filters and a second-shift view | **Trace access** for original evidence. **Review → What-if drill** for fictional links across services. **Compare shifts** for aggregate differences. |
| 7 · Respond | Account, export and integration playbooks with owner, containment, rollback and closure | [Playbooks](playbooks.md) |
| 8 · Protect | Per-exercise browser decisions and redacted summaries. Local revision history, expiry and restore. | [Data lifecycle](replay.md#save-restore-and-share-decisions) and `tests/test_replay.py` |
| 9 · Evaluate | A separate shift, key-free challenge page, frozen-rule replay and blind AI review | [Scorecard](evaluation/scorecard.md) and `python3 scorecard.py --check` |
| 10 · Handoff | Reproducible source, offline releases, worked evidence and limitations | [GitHub Actions](https://github.com/Zelvf/nightwatch-soc/actions/workflows/ci.yml) and the [release assets](https://github.com/Zelvf/nightwatch-soc/releases/latest) |

## Evidence boundaries

| Source | What the original event can establish | What needs separate records |
| --- | --- | --- |
| Console | Account, IP, operation, timestamp, status and response size | Owner, MFA, device, session, approval and file contents |
| Webhook | Timing, source and receiver response | Sender identity, delivery IDs, change history and backlog |
| API | Lookup result, IP and volume | Calling application, person and purpose |

All input enters through a bounded parser. The builder correlates account and source activity, then checks each evidence link before embedding it in an HTML file. The file restricts scripts and styles to its bundled code and does not need an external server. The synthetic continuation is bound to the exact demo version and stays outside the evidence arrays. An independent challenge uses a different exercise version and excludes its key.

## Local access and limitations

- Use a separate browser profile or private workstation for any sensitive training notes. Browser storage, JSON backups and the SQLite file are unencrypted. File access is the protection boundary. Use fictional material only.
- The replay CLI creates new private files on POSIX, refuses to overwrite existing exports, and previews expiry before removal. No scheduled deletion runs. Clear browser notes and dispose of downloaded copies separately.
- A backup is the latest revision per case. Import each revision into SQLite to retain its history. A redacted summary omits free text, addresses and event details. It still contains case IDs, which may repeat across exercises.
- Preserve the original files and the shift version together. A six-second gap cannot prove who was at a keyboard. High priority does not establish a breach.
- The challenge is blind until the key is opened. Its score measures one synthetic sample, not production performance. The independent analyst was an AI reviewer. Decision intervals must not be used as human response-time targets.

## Next experiment

Collect a fresh simulated week with approval records and independent owner confirmations. Test whether requiring an exact approved job match reduces unnecessary export reviews while keeping disputed exports visible. Evaluate against a new, untouched shift.
