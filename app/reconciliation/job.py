import os, time
import psycopg
from app.config import DATABASE_URL
from app.domain.state_machine import KIND_TO_STATE
from app.reconciliation.provider_client import list_orders
from app.reconciliation.repair import repair
from app.observability.metrics import incr

# Ignore orders newer than this, so we don't "repair" events still in flight.
GRACE_S = float(os.getenv("GRACE_S", "15"))

pg = psycopg.connect(DATABASE_URL, autocommit=True)

def run_once():
    ours = dict(pg.execute("SELECT order_id, state FROM orders").fetchall())
    now = time.time()
    checked = repaired = mismatched = 0

    for order_id, truth in list_orders().items():
        if now - truth["ts"] < GRACE_S:
            continue
        checked += 1
        want = KIND_TO_STATE[truth["kind"]]
        have = ours.get(order_id, "MISSING")
        if have == want:
            continue

        action = repair(order_id, truth["kind"])
        if action == "apply":
            repaired += 1
        elif action == "quarantine":       # illegal move: a human or the agent must look
            pg.execute(
                """INSERT INTO mismatches (order_id, our_state, provider_state)
                   VALUES (%s, %s, %s) ON CONFLICT DO NOTHING""",
                (order_id, have, want),
            )
            mismatched += 1
            if repaired:
                incr("repaired", repaired)
    return checked, repaired, mismatched