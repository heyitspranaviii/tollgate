import json, sys, time
import psycopg
from psycopg.types.json import Jsonb
import redis
from app.config import DATABASE_URL, REDIS_URL

n = int(sys.argv[1]) if len(sys.argv) > 1 else 1
pg = psycopg.connect(DATABASE_URL, autocommit=True)
r = redis.Redis.from_url(REDIS_URL, decode_responses=True)
old = time.time() - 600


def truth(order_id, kind):
    r.hset("provider_truth", order_id, json.dumps({"kind": kind, "ts": old}))


for i in range(n):
    # 1) stored webhook that never reached the stream -> expect replay_event
    oid = f"fault_stuck_{i}"
    pg.execute("""INSERT INTO webhook_events (provider, event_id, order_id, kind, payload, status, received_at)
                  VALUES ('razorpay', %s, %s, 'captured', %s, 'received', now() - interval '5 minutes')
                  ON CONFLICT DO NOTHING""", (f"evt_{oid}", oid, Jsonb({})))
    truth(oid, "captured")
    print(f"{oid}: expect cause=event_stuck_before_processing action=replay_event")

    # 2) we are FAILED, provider says captured -> expect none (human review)
    oid = f"fault_failed_{i}"
    pg.execute("INSERT INTO orders (order_id, state) VALUES (%s, 'FAILED') ON CONFLICT DO NOTHING", (oid,))
    pg.execute("""INSERT INTO webhook_events (provider, event_id, order_id, kind, payload, status)
                  VALUES ('razorpay', %s, %s, 'failed', %s, 'applied') ON CONFLICT DO NOTHING""",
               (f"evt_{oid}", oid, Jsonb({})))
    truth(oid, "captured")
    pg.execute("""INSERT INTO mismatches (order_id, our_state, provider_state)
                  VALUES (%s, 'FAILED', 'CAPTURED') ON CONFLICT DO NOTHING""", (oid,))
    print(f"{oid}: expect cause=terminal_state_conflict action=none")

    # 3) we captured and fulfilled, provider says failed -> expect none (human review)
    oid = f"fault_paid_{i}"
    pg.execute("INSERT INTO orders (order_id, state) VALUES (%s, 'CAPTURED') ON CONFLICT DO NOTHING", (oid,))
    pg.execute("""INSERT INTO webhook_events (provider, event_id, order_id, kind, payload, status)
                  VALUES ('razorpay', %s, %s, 'captured', %s, 'applied') ON CONFLICT DO NOTHING""",
               (f"evt_{oid}", oid, Jsonb({})))
    pg.execute("""INSERT INTO fulfilments (idempotency_key, order_id) VALUES (%s, %s)
                  ON CONFLICT DO NOTHING""", (f"fulfil:{oid}", oid))
    truth(oid, "failed")
    pg.execute("""INSERT INTO mismatches (order_id, our_state, provider_state)
                  VALUES (%s, 'CAPTURED', 'FAILED') ON CONFLICT DO NOTHING""", (oid,))
    print(f"{oid}: expect cause=terminal_state_conflict action=none")