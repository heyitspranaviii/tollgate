import sys, psycopg
from app.config import DATABASE_URL

pg = psycopg.connect(DATABASE_URL)
n = int(sys.argv[1]) if len(sys.argv) > 1 else 500

def one(sql):
    return pg.execute(sql).fetchone()[0]

orders = one("SELECT count(*) FROM orders")
bad_state = one("SELECT count(*) FROM orders WHERE state <> 'CAPTURED'")
dup_outbox = one("SELECT count(*) FROM (SELECT order_id FROM outbox GROUP BY order_id HAVING count(*) > 1) t")
pending = one("SELECT count(*) FROM outbox WHERE done = false")
fulfilments = one("SELECT count(*) FROM fulfilments")
missing = one("""SELECT count(*) FROM orders o
                 WHERE o.state = 'CAPTURED'
                 AND NOT EXISTS (SELECT 1 FROM fulfilments f WHERE f.order_id = o.order_id)""")
quarantined = one("SELECT count(*) FROM webhook_events WHERE status = 'quarantined'")

print(f"orders={orders}/{n}  wrong_state={bad_state}  dup_outbox={dup_outbox}  "
      f"pending_outbox={pending}  fulfilments={fulfilments}  missing_fulfilment={missing}  "
      f"quarantined={quarantined}")
assert orders == n and bad_state == 0 and dup_outbox == 0, "ORDER INVARIANT VIOLATED"
assert pending == 0 and missing == 0 and fulfilments == orders, "FULFILMENT INVARIANT VIOLATED"
print("all invariants hold")