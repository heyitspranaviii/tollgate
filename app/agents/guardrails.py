MAX_STEPS = 6          # model rounds per case
MAX_TOKENS = 20000     # rough cost cap per case
ALLOWED_ACTIONS = {"synthetic_event", "replay_event", "none"}
ALLOWED_KINDS = {"authorized", "captured", "failed", "refunded"}


class GuardrailError(Exception):
    pass


def check_budget(step, tokens):
    if step >= MAX_STEPS:
        raise GuardrailError(f"step cap reached ({MAX_STEPS})")
    if tokens >= MAX_TOKENS:
        raise GuardrailError(f"token cap reached ({MAX_TOKENS})")


def validate_action(action, args):
    """A proposal is only accepted if it is on the allowlist."""
    if action not in ALLOWED_ACTIONS:
        raise GuardrailError(f"action not allowed: {action}")
    if action == "none":
        return
    if not args.get("order_id"):
        raise GuardrailError("order_id required")
    if action == "synthetic_event" and args.get("kind") not in ALLOWED_KINDS:
        raise GuardrailError(f"bad event kind: {args.get('kind')}")
    if action == "replay_event" and not args.get("event_id"):
        raise GuardrailError("event_id required for replay")