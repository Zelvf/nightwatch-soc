# Nightwatch SOC

[![CI](https://github.com/Zelvf/nightwatch-soc/actions/workflows/ci.yml/badge.svg)](https://github.com/Zelvf/nightwatch-soc/actions/workflows/ci.yml)

**An offline incident investigation lab.** Follow a suspicious sign-in through an export, determine what the records can prove and hand the case to a service owner. Every event is synthetic. Each download is a standalone HTML file with no server, accounts or network connection required.

[Download the guided lab](https://github.com/Zelvf/nightwatch-soc/releases/latest/download/Nightwatch.html) · [Download the blind challenge](https://github.com/Zelvf/nightwatch-soc/releases/latest/download/Challenge.html) · [Read the incident review](docs/incident-review.md)

![Nightwatch's worked review of the four simulated alerts](docs/images/review.png)

## Start with the evidence

Open the downloaded HTML file in a browser with JavaScript enabled. The guided lab covers 213 events and four cases in one hour.

1. Open **Large export after sign-in**. Expand the timeline to find the response size and elapsed time.
2. Choose **Compare IPs** and **Trace access**. Check what other addresses and accounts were active. Select a record to inspect the underlying event.
3. Use **Record decision** to cite a record and identify a check that would change your decision. **Export report** saves your handoff locally.
4. Open **Review → Findings** for the completed analysis. **What-if drill** is a separate fictional continuation with new identity and reporting records. Filter by session or request to follow the event across services.
5. Use **Compare shifts**, **Playbooks** and **My notes** for baseline comparisons, response rehearsals, JSON backups and redacted summaries.

The [case file](docs/cases/NW-473591D6F2AA.md) links conclusions to the exact original rows. It distinguishes missing evidence from negative results. No live account was accessed or changed.

## Evaluate the detector

The team evaluated three rule configurations on seven synthetic development shifts, froze the selected thresholds, and ran a different 679-event shift. A separate AI reviewer recorded decisions from the raw events without the scenario key. The challenge file contains alerts, not the expected outcomes. Its record and case IDs are local to that shift.

<details>
<summary>Reveal results and validation limits</summary>

The detector found five of six positive scenarios, with one false alarm and one miss. Precision and recall were both 83.3% on this small constructed sample. The alert threshold missed four disputed sign-in attempts and flagged a scheduled administrator export. These numbers describe the exercise only.

- [Threshold comparison and holdout performance](docs/benchmark.md)
- [Blind AI review and decision timing](docs/evaluation/scorecard.md)
- [Separate scenario key](fixtures/holdout-labels.json)

</details>

## Reproduce the release

Python 3.11 or 3.13 and the standard library cover the build. The JavaScript checks use Node.js 20 or later with no installed packages.

```sh
git clone https://github.com/Zelvf/nightwatch-soc.git
cd nightwatch-soc
python3 build.py
python3 build.py --input fixtures/holdout.ndjson --output Challenge.html
python3 context_ip.py --case NW-473591D6F2AA
python3 -m unittest discover -s tests -v
node --test tests/compare.test.cjs
python3 review.py --check
python3 scorecard.py --check
```

[CI](.github/workflows/ci.yml) regenerates both shifts, runs the tests, checks the reports and compares successive offline builds byte for byte. The release provides SHA-256 checksums for downloads.

## Implementation

| Area | Code and operating notes |
| --- | --- |
| Ingestion | [Validate canonical and Unix millisecond records](ingest.py), enforce field limits and reject duplicates. |
| Replay | [SQLite guide](docs/replay.md) for atomic imports, quality flags, shift comparisons, revision history, backup and per-exercise expiry. |
| Detection | [Rolling windows and correlation](detections.py) with [rule definitions and boundaries](ENGINE.md). |
| Investigation | [IP history](context_ip.py), [session references](identity.py), [source scope](source_scope.py) and [pair selection](trace_access.py). |
| Analyst workflow | [Dashboard](ui/), [response playbooks](docs/playbooks.md), [worked assessment](review.py) and [project scope](docs/delivery.md). |
| Evaluation | [Development fixtures](fixtures/week.py), [frozen thresholds](evaluation.py) and [independent assessment](scorecard.py). |

## Data handling

Use only fictional records. Validation cannot identify sensitive text inside otherwise valid labels. Each HTML file contains its event data. Browser storage, SQLite and downloaded files are unencrypted. A full report or backup can include note text. The redacted summary contains only case IDs and actions. Keep custom data and notes outside Git.

The response exercises draw on [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final). The [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude) informed the fields omitted from this lab.
