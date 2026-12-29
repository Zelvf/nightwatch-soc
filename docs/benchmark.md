# Detection benchmark

Seven independently replayed, one-hour development shifts contain **978 synthetic events** and 31 reviewed scenarios. Fourteen require investigation. The other 17 cover seven approved audit jobs, seven shared-office retry sequences and three planned service interruptions. The original demonstration and the separate evaluation shift play no part in choosing the thresholds.

## Reproduce the comparison

Run these commands from the repository root using Python 3.9 or later.

```sh
python3 evaluation.py
python3 -m unittest discover -s tests -p test_evaluation.py
```

The first command prints the baseline, candidate profiles, selected profile and frozen values as JSON. To inspect one development shift without exposing its answer key, use the code below. Change the day index from 0 through 6 to select a different shift.

```sh
python3 - <<'PY'
from fixtures.week import generate_shift
from pathlib import Path
import json

events, _ = generate_shift(0)
folder = Path("local")
folder.mkdir(exist_ok=True)
with (folder / "day.ndjson").open("w", encoding="utf-8") as out:
    for event in events:
        print(json.dumps(event), file=out)
PY
python3 build.py --input local/day.ndjson --output Practice.html
```

## Observed workload

The [week generator](../fixtures/week.py) covers 1–7 December 2026, 09:00–09:59 UTC. Each role comes from the fictional account prefix. The table includes 874 routine records, including approved exceptions, and excludes all records assigned to the 14 positive scenarios. Sizes use decimal units.

| Service | Role | Events | Rejected requests | Successful exports | Observed export size |
| --- | --- | ---: | ---: | ---: | --- |
| API | Unassigned | 420 | 0 | 0 | — |
| Admin console | Admin | 77 | 0 | 7 | 4.2–7.5 MB |
| Admin console | Operations | 208 | 47 | 7 | 170–356 kB |
| Webhook | Unassigned | 169 | 29 | 0 | — |

The audit job runs daily at 09:10 UTC. Planned callback interruptions start at 09:20 on 1, 3 and 6 December. Two operations accounts share one office address. The engine groups sign-in failures by both account and source, so it does not pool attempts by different people.

The simulation keeps expected outcomes in a separate list. The detector sees only the canonical events. In particular, neither role nor time of day proves that a given export was approved. The workload ranges describe this exercise and should not be applied to real accounts.

## Threshold selection and freeze

We tested three combinations of failed sign-in count, rejected callback count and minimum export size. Every profile uses the same [time windows](../ENGINE.md#how-cases-form). The exercise charges three points for a missed incident and one point each for a false alarm, duplicate or wrong rule classification. This reflects a preference for finding incidents while limiting unnecessary reviews. The existing profile wins a tie.

| Profile | Sign-ins / callbacks / MB | Found | False alarms | Missed | Duplicates | Wrong rule | Precision | Recall | Cost |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Default** | **5 / 10 / 5** | **13** | **9** | **1** | **0** | **0** | **59.1%** | **92.9%** | **12** |
| Sensitive | 4 / 8 / 4 | 14 | 14 | 0 | 0 | 0 | 50.0% | 100% | 14 |
| Selective | 6 / 12 / 7 | 9 | 1 | 5 | 0 | 0 | 90.0% | 64.3% | 16 |

**Decision.** Keep the default. The sensitive profile found one additional disputed sequence of four failed sign-ins and generated five more false alarms. The selective profile missed two disputed login sequences, two unscheduled delivery interruptions and one unapproved export. At the selected thresholds, the nine false alarms came from five approved jobs, two verified retry sequences and two planned interruptions. A useful follow-up would test whether verified job and maintenance records reduce that review load.

The frozen values are explicit in [evaluation.py](../evaluation.py). The command stops if the development winner changes. Adding or changing a profile after reviewing the holdout requires a fresh independent exercise. To try alternative thresholds on local development rows, call `detect(events, Thresholds(login_count=6, webhook_count=12, export_bytes=7_000_000))` using the classes in [detections.py](../detections.py).

## Score an independent shift

Complete the blind review before running the following command. It reveals the evaluation labels and their reasoning.

```sh
python3 evaluation.py --holdout
```

The evaluator loads `fixtures/holdout.ndjson`, runs the frozen detector and then opens `fixtures/holdout-labels.json`. A key contains a list of objects. Each names a nonempty array of event IDs in `ids`, the expected `rule` (or null for a reviewed negative), and a `reason`. Event IDs must exist in the shift and cannot repeat across scenarios. Unlabeled background is considered benign.

Each alert is assigned to the positive scenario with the most shared evidence IDs. A tie favors the correct rule, then the earlier entry in the key. Each incident earns credit once. Where alerts repeat, the correctly classified alert with the most shared evidence takes priority, with case ID breaking remaining ties. An incorrect rule still finds the incident and counts as a separate mismatch. An alert with no positive overlap counts as a false alarm. Review the detailed matches when an alert combines multiple scenarios.

Precision divides credited incidents by all alerts, including duplicates. Recall divides credited incidents by all positive scenarios. A zero denominator gives JSON null. Metrics pool the counts across shifts. The benchmark measures detector behavior on a small, constructed sample. A high score does not establish production readiness or a human analyst's accuracy.

<details>
<summary>Reveal the independent results and two disputed scenarios</summary>

The repository records the [threshold freeze](https://github.com/Zelvf/nightwatch-soc/commit/c5a66ee3d38a41359ddeb4a9fce9d29df6a87c53) before the [independent review](https://github.com/Zelvf/nightwatch-soc/commit/7cc96ad79d95d0ff0806d752f2390ac39b230046). No rule changed after the key was opened.

| Simulated shift | Events | Positive scenarios | Reviewed negatives | Alerts | Found | False alarms | Missed | Duplicates | Wrong rule |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 21 December 2026 | 679 | 6 | 3 | 6 | 5 | 1 | 1 | 0 | 0 |

**Precision and recall both equal 5/6 (83.3%).** Five alerts mapped to five distinct incidents. Each matched the expected rule. The two errors need different evidence.

- **False alarm.** [Event 0160](../fixtures/holdout.ndjson#L160) recorded an administrator export of 5,967,144 bytes. It correctly crossed the size threshold. The separate simulation key says an approved reporting job covered the export. The log alone did not establish that approval.
- **Miss.** [Events 0588 through 0612](../fixtures/holdout.ndjson#L588-L612) include four 401 sign-in denials for one account and source in 186 seconds. The key says the user disputed all four. The five-attempt threshold was never reached. The sensitive development profile caught one additional disputed incident but generated five extra false alarms, so this miss warrants a new experiment with fresh evaluation data.

The [scenario key](../fixtures/holdout-labels.json) represents fictional owner and service-provider confirmations. It is separate from the operational records and is available after review for reproducibility. Event and case IDs repeat across exercises, so include the shift when citing either.

</details>
