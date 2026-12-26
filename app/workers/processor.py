import psycopg
from app.config import DATABASE_URL
from app.domain.state_machine import decide

pg = psycopg.connect(DATABASE_URL)

def process(event):
    with pg.transaction():
        pg.execute("INSERT INTO orders (order_id) VALUES (%s) ON CONFLICT DO NOTHING",
                   (event["order_id"],))
        row = pg.execute("SELECT state FROM orders WHERE order_id=%s FOR UPDATE",
                         (event["order_id"],)).fetchone()
        action, new_state = decide(row[0], event["kind"])

        if action == "apply":
            pg.execute("UPDATE orders SET state=%s, updated_at=now() WHERE order_id=%s",
                       (new_state, event["order_id"]))
            if new_state == "CAPTURED":
                pg.execute("INSERT INTO outbox (order_id, kind) VALUES (%s, 'fulfil')",
                           (event["order_id"],))

        status = {"apply": "applied", "ignore": "ignored", "quarantine": "quarantined"}[action]
        pg.execute("UPDATE webhook_events SET status=%s WHERE provider=%s AND event_id=%s AND status = 'received'",
                   (status, event["provider"], event["event_id"]))
    return action