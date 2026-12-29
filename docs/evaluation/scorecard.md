# Blind exercise | Results

The frozen detector found **5 of 6 incidents** in 679 synthetic events. There were 1 false alarms and 1 misses. Precision was 83.3% and recall was 83.3%.

## Independent AI triage

An AI reviewer received only the raw events. It recorded decisions before the scenario key was opened. Each group below is tied to a scenario by overlapping event IDs. A hold remains an open investigation. It receives no credit as an escalation.

| Scenario type | Escalate | Hold | Close |
| --- | ---: | ---: | ---: |
| Positive | 5 | 1 | 0 |
| Negative | 0 | 2 | 1 |
| Unlabelled | 0 | 1 | 0 |

Five positive scenarios were escalated. The reviewer held the four-denial case that the detector missed. Two benign scenarios remained on hold, including the approved export that triggered a false alarm. The shared gateway was closed. One API availability concern lay outside the scenario key and is reported separately.

## Decision log

| First record | AI decision | Confidence | Key | Detector | Elapsed | Interval |
| --- | --- | --- | --- | --- | ---: | ---: |
| [evt-0088](../../fixtures/holdout.ndjson#L88) | escalate | high | Positive | hit | 17 s | 17 s |
| [evt-0325](../../fixtures/holdout.ndjson#L325) | escalate | high | Positive | hit | 21 s | 4 s |
| [evt-0442](../../fixtures/holdout.ndjson#L442) | escalate | medium | Positive | hit | 25 s | 4 s |
| [evt-0184](../../fixtures/holdout.ndjson#L184) | escalate | medium | Positive | hit | 37 s | 12 s |
| [evt-0378](../../fixtures/holdout.ndjson#L378) | hold | medium | Negative | no alert | 41 s | 4 s |
| [evt-0231](../../fixtures/holdout.ndjson#L231) | escalate | medium | Positive | hit | 45 s | 4 s |
| [evt-0588](../../fixtures/holdout.ndjson#L588) | hold | medium | Positive | missed | 51 s | 6 s |
| [evt-0004](../../fixtures/holdout.ndjson#L4) | close | medium | Negative | no alert | 64 s | 13 s |
| [evt-0154](../../fixtures/holdout.ndjson#L154) | hold | medium | Negative | false alarm | 70 s | 6 s |
| [evt-0047](../../fixtures/holdout.ndjson#L47) | hold | medium | Unlabelled | unscored | 75 s | 5 s |

The measured run took 92 seconds including final checks. Elapsed time starts at the first log entry. Intervals measure time since the preceding decision or start. They include shared analysis and tool time, so they cannot measure individual case effort or predict human response times.

## Evidence and first actions

### evt-0088 · Escalate

Six denials precede a successful ops.javed login, view and 10.4 MB export on 198.51.100.157 while activity continues on .124. A second authorized device is possible.

**Proposed action** · Preserve login and export records, isolate the .157 session in simulation and verify the export with Javed through a trusted channel.

**Key revealed after review** · The account owner denies the second session and the download.

### evt-0325 · Escalate

ops.verne viewed then exported 18.3 MB in 34 seconds from 203.0.113.237, with no login there in this window. The usual .191 session was active nearby. A prior session or VPN change is possible.

**Proposed action** · Preserve session and export details, suspend the .237 session in simulation and verify the device and data scope with Verne.

**Key revealed after review** · A data owner confirms this bulk export was unauthorized. Session origin is unknown.

### evt-0442 · Escalate

Six rejected logins on 198.51.100.198 precede a successful ops.mensah login and view while .186 is active. The subsequent small export uses .186. Device identity is missing.

**Proposed action** · Preserve the .198 session and check MFA and device history with Mensah in simulation before linking any export to that session.

**Key revealed after review** · The user denies this successful session. The logs establish no export from its address.

### evt-0184 · Escalate

203.0.113.140 sent 13 rejected webhooks in 110 seconds with no successful traffic in the shift. Unrecognized sender activity or a broken integration could cause this.

**Proposed action** · Retain rejection metadata and check sender registration and signature error logs in simulation. Keep signature checks enabled.

**Key revealed after review** · The partner confirms this sender is unregistered. All reported requests were rejected.

### evt-0378 · Hold

Eight denials from established sender .188 have increasing intervals and success resumes at 08:50:58. Retries are plausible. Delivery IDs are missing.

**Proposed action** · Compare simulated delivery IDs and signing key changes with the integration owner and check for any undelivered items.

**Key revealed after review** · The partner confirmed a temporary configuration problem and successful recovery.

### evt-0231 · Escalate

Seven denials on admin.ellis in under four minutes from .176 while the usual .203 source is active. Targeting of a privileged account merits review. All requests here failed and a policy block is plausible.

**Proposed action** · Check simulated identity-provider reason codes and verify device ownership with Ellis. Watch for a later success from the same source.

**Key revealed after review** · The administrator denies the attempts. No successful sign-in from this source is recorded.

### evt-0588 · Hold

Four failed ops.kwan logins span three minutes on .211 while .112 remains active. No .211 success appears. An outdated client or another unauthorized login attempt could explain this.

**Proposed action** · Check the simulated device history and ask Kwan whether they recognize the login sequence. Monitor for more failures or a success.

**Key revealed after review** · The user denied all four attempts from this second address. No success was recorded.

### evt-0004 · Close

Three operators each have two denials then a successful login from .112 at shift start. All continue routine activity there for over 80 minutes. A shared gateway is plausible, though device data is absent.

**Proposed action** · Record the shared-gateway hypothesis in simulation and reopen if the network inventory or sign-in devices contradict it.

**Key revealed after review** · Three staff on the same office network confirmed routine sign-in retries.

### evt-0154 · Hold

admin.rey exported 0.84 MB then 5.97 MB within 31 seconds from the same source used throughout the shift. This may be a scheduled report. Authorization is absent from the log.

**Proposed action** · Check the simulated report schedule and export audit scope for Rey before requesting any access change.

**Key revealed after review** · The signed reporting schedule covers this export from the administrator's usual workstation.

### evt-0047 · Hold

Ten of 318 lookups returned 503 across four clients. Every affected client's next lookup succeeded, suggesting intermittent service trouble. The error budget is unknown.

**Proposed action** · Compare the simulated 503 rate with the service baseline and check upstream health near 08:24 UTC when two clients failed 21 seconds apart.

**Key revealed after review** · No scenario label.

## Limits and reproduction

This small constructed shift is a functional test. The blind notes contain hypotheses. For example, a previous address is not proof of a usual session or device. Verify a specific session reference before simulating containment. The detector did not use the AI decisions or the key. Neither test establishes real-world effectiveness.

Inspect the [original decisions](blind-review.json), [timing log](timing.txt) and [detection benchmark](../benchmark.md). Run `python3 scorecard.py --check` from the project root.
