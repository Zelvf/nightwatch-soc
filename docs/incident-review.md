# Nightwatch | Incident review and handoff

**15 December 2026 · 09:00–09:59 UTC · Simulated shift · 213 events**

## Decision for the service owner

**Escalate the export for urgent verification.** Keep the incident open. The console returned 12.8 MB after an unusual sign-in. The logs do not establish whether the account owner approved the action or whether anyone received the data.

The earlier address and the flagged one produced page views six seconds apart. The flagged address appeared only on ops.lee. The available hour contains no attempts involving another account from that address.

## What the original records establish

| Question | Finding | Evidence needed to resolve it |
| --- | --- | --- |
| Same device or session? | Unknown for all three event pairs. | Session and device audit references for the two sign-ins, views and export. |
| Other accounts on 198.51.100.73? | None observed in 11 events. | A longer window to extend the finding beyond this hour. |
| MFA completed or approved by the owner? | Unknown. HTTP 200 records login success only. | Identity-provider decision plus independent owner confirmation. |
| Export contents and approval? | Only the response length of 12,800,000 bytes is recorded. | Manifest, permission record, job approval and destination receipt. |

## Queue handoff

### Export after repeated sign-in failures

**Escalate** · Critical · NW-473591D6F2AA · Identity lead and data owner

Eight denials preceded a successful login from a new address. A 12.8 MB export followed 42 seconds later. The earlier address was active in between. Only ops.lee appears in the 11 requests from the flagged IP.

Preserve the records and request an independent owner confirmation, MFA decision, session audit and export manifest. Escalate for urgent review while authorization remains unresolved.

| Event | UTC | Source | Action | HTTP | Response bytes |
| --- | --- | --- | --- | ---: | ---: |
| evt-0118 | 09:31:24 | 198.51.100.73 | login | 200 | 654 |
| evt-0120 | 09:31:35 | 192.0.2.44 | view | 200 | 4,001 |
| evt-0121 | 09:31:41 | 198.51.100.73 | view | 200 | 3,762 |
| evt-0126 | 09:32:06 | 198.51.100.73 | export | 200 | 12,800,000 |

### Rejected callbacks

**Investigate further** · High · NW-653D5F2ACCAF · Integration owner

Twelve callback requests returned 403 in 88 seconds. Successful calls bracket the burst. The next successful response cannot establish delivery of the rejected requests.

Reconcile sender delivery IDs and the receiver queue. Check for an approved configuration change. Escalate any missing or duplicated delivery.

| Event | UTC | Source | Action | HTTP | Response bytes |
| --- | --- | --- | --- | ---: | ---: |
| evt-0059 | 09:18:50 | 203.0.113.22 | webhook | 200 | 18 |
| evt-0060 | 09:19:40 | 203.0.113.22 | webhook | 403 | 76 |
| evt-0075 | 09:21:08 | 203.0.113.22 | webhook | 403 | 76 |
| evt-0076 | 09:21:26 | 203.0.113.22 | webhook | 200 | 18 |

### Large standalone export

**Investigate further** · Medium · NW-C59142ED7D7B · Reporting service owner

The 8.4 MB response followed an earlier sign-in from the same IP. A later export was smaller. Neither the account name nor the address establishes approval.

Match the timestamp, destination and permitted dataset to a scheduled job. Escalate if no approved job matches.

| Event | UTC | Source | Action | HTTP | Response bytes |
| --- | --- | --- | --- | ---: | ---: |
| evt-0005 | 09:02:04 | 192.0.2.12 | login | 200 | 654 |
| evt-0043 | 09:12:12 | 192.0.2.12 | export | 200 | 8,400,000 |
| evt-0204 | 09:56:07 | 192.0.2.12 | export | 200 | 684,000 |

### Repeated sign-in failures

**Investigate further** · Medium · NW-66171CE2E9D8 · Identity support

Six attempts received 401 over 150 seconds, each 30 seconds apart. No successful action for ops.chen appears in this hour. A retrying client could explain that spacing.

Check the client inventory and the next shift for continued failures or a successful login. Escalate an unrecognized client or unexpected success.

| Event | UTC | Source | Action | HTTP | Response bytes |
| --- | --- | --- | --- | ---: | ---: |
| evt-0160 | 09:43:12 | 203.0.113.61 | login | 401 | 91 |
| evt-0165 | 09:44:42 | 203.0.113.61 | login | 401 | 91 |
| evt-0171 | 09:45:42 | 203.0.113.61 | login | 401 | 91 |

## Decision boundary

The initial decision was to investigate. The IP and account checks narrowed the scope but did not establish permission. The escalation above is a recommendation within the exercise. No account, message, callback or job was changed.

This handoff excludes the optional fictional continuation. The four decisions are analyst assessments, separate from the detector's priority labels.
