import psycopg
from psycopg.types.json import Jsonb
from app.config import DATABASE_URL
from app.domain.events import make_event
from app.workers import locks
from app.workers.processor import process

pg = psycopg.connect(DATABASE_URL, autocommit=True)

def repair(order_id, kind):
    """Apply a synthetic event through the same lock and state machine as real webhooks."""
    event = make_event("recon", f"recon_{order_id}_{kind}", order_id, kind,
                       {"source": "reconciliation"})
    token = locks.acquire(order_id)
    if token is None:
        return "busy"                      # a worker has it; next cycle will retry
    try:
        pg.execute(                        # audit trail, like any other event
            """INSERT INTO webhook_events (provider, event_id, order_id, kind, payload)
               VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING""",
            (event["provider"], event["event_id"], order_id, kind, Jsonb(event["payload"])),
        )
        return process(event)              # apply | ignore | quarantine
    finally:
        locks.release(order_id, token)