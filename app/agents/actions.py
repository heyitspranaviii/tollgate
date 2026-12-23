from app.agents.guardrails import validate_action
from app.domain.events import make_event
from app.ingestion.publisher import publish
from app.reconciliation.repair import repair


def execute(action, args):
    validate_action(action, args)             # checked again at execution time
    if action == "replay_event":
        event = make_event(args["provider"], args["event_id"], args["order_id"],
                           args["kind"], {"source": "agent_replay"})
        publish(event)                        # normal path: stream -> worker -> state machine
        return "event republished to the stream"
    if action == "synthetic_event":
        return f"state machine result: {repair(args['order_id'], args['kind'])}"
    return "acknowledged, no change made"