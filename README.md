# Nightwatch SOC

[![CI](https://github.com/Zelvf/nightwatch-soc/actions/workflows/ci.yml/badge.svg)](https://github.com/Zelvf/nightwatch-soc/actions/workflows/ci.yml)

**Investigate a simulated security incident from the first alert to the analyst’s handoff.** Nightwatch turns application logs into an offline case queue. Expand a timeline, compare source addresses and trace each decision to the event that supports it.

[Download the offline lab](https://github.com/Zelvf/nightwatch-soc/releases/latest/download/Nightwatch.html) · [Read the case study](docs/cases/NW-473591D6F2AA.md) · [Explore the rules](ENGINE.md#how-cases-form)

![Nightwatch case queue with an IP history comparison and links to supporting events](docs/images/ip-review.png)

## Investigate the first case

Open the downloaded `Nightwatch.html` in a browser with JavaScript enabled. The file includes all code, styles and synthetic events. It works without a server or network connection.

1. Select **Large export after sign-in**. Expand the timeline and calculate how quickly the export followed the successful sign-in.
2. Choose **Compare IPs**. Did the account use the flagged address before this case? Open **Related events** and search for `09:31:` to see what else happened that minute.
3. Select **Trace access**. Compare device and session evidence for specific event pairs, then check the full shift for other accounts associated with the flagged IP.
4. Choose **Record decision**. Cite a specific event, explain your reasoning and name one missing record that could change your conclusion. **Export report** saves the handoff as plain text.

The exercise covers one hour, 213 fictional events and four cases. The [worked investigation](docs/cases/NW-473591D6F2AA.md) shows how to document a decision when the available evidence is incomplete.

## How the lab works

| Stage | Implementation | Result |
| --- | --- | --- |
| Validate | [ingest.py](ingest.py) | Read bounded NDJSON, enforce eight fields, reject duplicate IDs and sort timestamps. |
| Correlate | [detections.py](detections.py) | Group rolling windows of rejected logins and webhook calls. Link qualifying sign-ins to large exports. |
| Investigate | [context_ip.py](context_ip.py) and [ui/compare.js](ui/compare.js) | Compare earlier successful console activity with the flagged address and identify other IPs active during the case. |
| Scope | [trace_access.py](trace_access.py) and [source_scope.py](source_scope.py) | Compare pairs of recorded actions, keep missing references unknown and separate rejected sign-ins from successful activity. |
| Review | [build.py](build.py) and [ui/](ui/) | Produce a self-contained HTML file with a searchable log, case timelines and downloadable reports. |

Priority guides the order of review. The tool cannot establish who controlled a device, whether an export was approved or what it contained. [Engine notes](ENGINE.md) cover exact thresholds, input limits and blind spots.

## Build from source

The builder uses the Python standard library. Python 3.11 and 3.13 are covered by CI.

```sh
git clone https://github.com/Zelvf/nightwatch-soc.git
cd nightwatch-soc
python3 build.py
python3 context_ip.py --case NW-473591D6F2AA
```

Open the generated `Nightwatch.html` locally. To change the scenario, follow the [fixture instructions](ENGINE.md#rebuild-the-exercise).

### Verify the build

```sh
python3 -m unittest discover -s tests -v
node --test tests/compare.test.cjs
```

The JavaScript checks use Node.js 20 or later and require no packages. They compare the browser logic with the Python results. [CI](.github/workflows/ci.yml) also regenerates the fixture and compares two builds byte for byte.

## Data handling

Use fictional data only. The validator limits addresses to documentation ranges, but it cannot recognize sensitive information inside valid labels. The HTML embeds every input event. Browser storage holds decisions locally when available. Keep a report before clearing storage or moving the file.

The lab takes no action against live accounts. The demo release contains only the bundled simulation. Keep custom fixtures, generated pages and analyst reports out of public commits.

## Roadmap

The [project plan](plan.json) is available inside the lab. The lab now accepts [optional synthetic device and session references](ENGINE.md#trace-access). The next milestone adds a second log format with a different clock convention. Later milestones cover multi-shift baselines, response playbooks and measurement against an unseen exercise.

The investigation workflow draws on [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final). The event schema follows the data minimization guidance in the [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).
