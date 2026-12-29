"""Summarize each exact source IP across a complete, validated shift."""

_SUCCESS_FIELDS = {"login": "logins", "view": "views", "export": "exports"}


def source_index(events):
    """Count named and anonymous activity across all services.

    A named HTTP success records an action associated with an account. Only a
    successful login counts as a sign-in. Rejected attempts stay separate.
    Timestamps are fixed-width UTC strings validated by ingest.load_events.
    """
    index = {}
    for event in events:
        ip, ts = event["source"], event["ts"]
        if ip not in index:
            index[ip] = {"total": 0, "first": ts, "last": ts, "unnamed": 0, "accounts": {}}
        source = index[ip]
        source["total"] += 1
        source["first"] = min(source["first"], ts)
        source["last"] = max(source["last"], ts)

        actor = event["actor"]
        if actor is None:
            source["unnamed"] += 1
            continue
        accounts = source["accounts"]
        if actor not in accounts:
            accounts[actor] = {
                "actor": actor, "events": 0, "successes": 0, "logins": 0,
                "rejections": 0, "views": 0, "exports": 0, "other": 0,
            }
        account = accounts[actor]
        account["events"] += 1
        status, action = event["status"], event["action"]
        if 200 <= status < 300:
            account["successes"] += 1
            if action in _SUCCESS_FIELDS:
                account[_SUCCESS_FIELDS[action]] += 1
        elif action == "login" and status in (401, 403):
            account["rejections"] += 1
        else:
            account["other"] += 1

    for source in index.values():
        accounts = source["accounts"]
        source["accounts"] = [accounts[name] for name in sorted(accounts)]
    return index
