# Response playbooks

Use these three tabletop procedures to rehearse an incident. All roles and contacts are fictional. Nightwatch never contacts an owner or changes a service. The procedures cover assessment, containment and recovery using [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) as a reference.

## Suspicious account use

**Decision owner and contacts**

Identity lead · Service desk and account owner

### Preserve and verify

Preserve request times, actor, result and source. Seek device and session references, the MFA decision, and confirmation through a separate verified contact route.

### Escalation criteria

Escalate a denied sign-in, an unknown session with privileged activity or repeated failures followed by a sensitive export. Record suspected access until independent evidence establishes unauthorized use.

### Simulated containment

Simulate revoking only the affected session and pausing privileged actions. Keep a record of the prior access state and the approver.

### Rollback and recovery

If a false alarm is verified, restore the original permissions through a fresh sign-in. Never restore a revoked session. Check that normal use succeeds and the suspect session stays invalid.

### Closure criteria

Require the identity lead to reconcile every active session, document owner confirmation or incident scope, and check the next shift for recurrence.

## Unusual export

**Decision owner and contacts**

Data owner · Reporting lead and incident coordinator

### Preserve and verify

Record the job ID, request ID, response length and access decision. Request the manifest, approved columns, purpose, destination and receipt record. Keep raw content out of the case note.

### Escalation criteria

Escalate a denied request from the owner, an unapproved dataset or an unexplained destination. Distinguish a successful response from confirmed downstream receipt.

### Simulated containment

Model pausing the affected job and restricting access to its output. Preserve audit records and document the current sharing permissions.

### Rollback and recovery

Restore the approved schedule and scoped permissions only after review. Run a harmless sample in the simulation and compare row count and destination against the approval.

### Closure criteria

Require data-owner sign-off on the scope, destination and any remaining exposure. Record unresolved delivery questions and an owner for follow-up.

## Rejected callbacks

**Decision owner and contacts**

Integration lead · Sending service owner and on-call operator

### Preserve and verify

Compare sender delivery IDs, receiver responses, queue depth and the change calendar. Check the last successful delivery before the burst and the first one after it.

### Escalation criteria

Escalate sustained rejections, unexplained changes, missing delivery IDs or duplicate processing. A later 200 alone cannot prove the queue recovered.

### Simulated containment

Simulate parking retries in a controlled queue. Leave request validation enabled. Preserve the configuration revision and the last processed delivery ID.

### Rollback and recovery

Roll back a faulty configuration to a reviewed revision in the exercise. Replay one test delivery twice and verify one recorded outcome before draining the queue.

### Closure criteria

Require sender and receiver totals to reconcile, the backlog to clear and normal error rates to return. Document the change owner and evidence for every exception.
