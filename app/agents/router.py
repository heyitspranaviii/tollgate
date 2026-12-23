import os
from app.agents.tools import rows

STUCK_AFTER_S = int(os.getenv("STUCK_AFTER_S", "60"))


def find_cases():
    cases = []
    for e in rows("""SELECT provider, event_id, order_id, kind FROM webhook_events
                     WHERE status = 'received' AND received_at < now() - make_interval(secs => %s)
                     ORDER BY received_at LIMIT 20""", (STUCK_AFTER_S,)):
        cases.append({"case_id": f"stuck:{e['provider']}:{e['event_id']}", "type": "stuck_event", **e})
    for m in rows("""SELECT id, order_id, our_state, provider_state FROM mismatches
                     WHERE NOT resolved ORDER BY id LIMIT 20"""):
        cases.append({"case_id": f"mismatch:{m['id']}", "type": "mismatch",
                      "order_id": m["order_id"], "our_state": m["our_state"],
                      "provider_state": m["provider_state"]})
    return cases


def fingerprint(case):
    """Same pattern -> same fingerprint -> the cached diagnosis is reused, no LLM call."""
    if case["type"] == "stuck_event":
        return "stuck_event"
    return f"mismatch:{case['our_state']}->{case['provider_state']}"