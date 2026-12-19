def make_event(provider, event_id, order_id, kind, payload):
    return {
        "provider": provider,
        "event_id": event_id,
        "order_id": order_id,
        "kind": kind,          # authorized | captured | failed | refunded
        "payload": payload,
    }