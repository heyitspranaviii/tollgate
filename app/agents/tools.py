import psycopg
from app.config import DATABASE_URL
from app.ingestion.dedup import r
from app.reconciliation.provider_client import get_order

# Read-only at the database level: any write attempt raises an error.
ro = psycopg.connect(DATABASE_URL, autocommit=True,
                     options="-c default_transaction_read_only=on")


def rows(sql, args=()):
    cur = ro.execute(sql, args)
    cols = [c.name for c in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def order_timeline(order_id):
    return rows("SELECT order_id, state, updated_at FROM orders WHERE order_id = %s", (order_id,))


def webhook_events(order_id):
    return rows("""SELECT provider, event_id, kind, status, received_at FROM webhook_events
                   WHERE order_id = %s ORDER BY received_at""", (order_id,))


def delivery_attempts(order_id):
    return {
        "outbox": rows("SELECT id, kind, done, created_at FROM outbox WHERE order_id = %s", (order_id,)),
        "fulfilments": rows("SELECT idempotency_key FROM fulfilments WHERE order_id = %s", (order_id,)),
    }


def provider_status(order_id):
    return get_order(order_id) or {"error": "provider has no record of this order"}


def dlq_inspect(limit=5):
    msgs = r.xrevrange("webhooks:dlq", count=int(limit))
    return [{"id": mid, "error": f.get("error"), "orig_id": f.get("orig_id"), "data": f.get("data")}
            for mid, f in msgs]


# name -> function, description, parameters. The LLM tool schema is built from this.
TOOLS = {
    "order_timeline":    {"fn": order_timeline, "desc": "Current state of an order in our database.",
                          "params": {"order_id": "string"}},
    "webhook_events":    {"fn": webhook_events, "desc": "Every webhook received for an order, with its outcome (applied, ignored, quarantined, received).",
                          "params": {"order_id": "string"}},
    "delivery_attempts": {"fn": delivery_attempts, "desc": "Outbox rows and fulfilment records for an order.",
                          "params": {"order_id": "string"}},
    "provider_status":   {"fn": provider_status, "desc": "What the payment provider says the true status of the order is.",
                          "params": {"order_id": "string"}},
    "dlq_inspect":       {"fn": dlq_inspect, "desc": "Most recent messages in the dead-letter queue with their errors.",
                          "params": {"limit": "integer, default 5"}},
}


def run_tool(name, args):
    if name not in TOOLS:
        raise ValueError(f"unknown tool: {name}")
    return TOOLS[name]["fn"](**args)