import os, random, sys, time
import psycopg
from app.config import DATABASE_URL
from app.fulfilment.service import fulfil

# Set CRASH_RATE=0.05 to simulate crashing after fulfilment but before marking done.
CRASH_RATE = float(os.getenv("CRASH_RATE", "0"))

pg = psycopg.connect(DATABASE_URL)

print("outbox relay started", flush=True)
while True:
    try:
        with pg.transaction():
            rows = pg.execute(
                """SELECT id, order_id FROM outbox
                   WHERE done = false ORDER BY id LIMIT 50
                   FOR UPDATE SKIP LOCKED"""
            ).fetchall()
            for outbox_id, order_id in rows:
                fulfil(order_id)
                if random.random() < CRASH_RATE:
                    raise RuntimeError("simulated crash before marking done")
                pg.execute("UPDATE outbox SET done = true WHERE id = %s", (outbox_id,))
    except Exception as e:
        print("relay error:", e, file=sys.stderr)   # transaction rolled back, rows retried
    if not rows:
        time.sleep(0.5)