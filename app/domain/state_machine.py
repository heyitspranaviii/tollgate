# Decide from current state + event kind, never from arrival time.

ALLOWED = {
    "CREATED":    {"authorized": "AUTHORIZED", "captured": "CAPTURED", "failed": "FAILED"},
    "AUTHORIZED": {"captured": "CAPTURED", "failed": "FAILED"},
    "CAPTURED":   {"refunded": "REFUNDED"},
    "FAILED":     {},
    "REFUNDED":   {},
}

RANK = {"CREATED": 0, "AUTHORIZED": 1, "CAPTURED": 2, "FAILED": 2, "REFUNDED": 3}
KIND_TO_STATE = {"authorized": "AUTHORIZED", "captured": "CAPTURED",
                 "failed": "FAILED", "refunded": "REFUNDED"}


def decide(current_state, kind):
    """Returns (action, new_state). action: apply | ignore | quarantine"""
    nxt = ALLOWED[current_state].get(kind)
    if nxt:
        return "apply", nxt
    target = KIND_TO_STATE.get(kind)
    if target is None:
        return "quarantine", current_state
    if target == current_state or RANK[target] < RANK[current_state]:
        return "ignore", current_state       # stale event
    return "quarantine", current_state       # illegal move