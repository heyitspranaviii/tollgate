import sys, psycopg
from app.config import DATABASE_URL

pg = psycopg.connect(DATABASE_URL)
n = int(sys.argv[1]) if len(sys.argv) > 1 else 500

bad_state = pg.execute("SELECT count(*) FROM orders WHERE state <> 'CAPTURED'").fetchone()[0]
orders = pg.execute("SELECT count(*) FROM orders").fetchone()[0]
dup_outbox = pg.execute(
    "SELECT count(*) FROM (SELECT order_id FROM outbox GROUP BY order_id HAVING count(*) > 1) t"
).fetchone()[0]
quarantined = pg.execute("SELECT count(*) FROM webhook_events WHERE status='quarantined'").fetchone()[0]

print(f"orders={orders}/{n}  wrong_state={bad_state}  dup_outbox={dup_outbox}  quarantined={quarantined}")
assert orders == n and bad_state == 0 and dup_outbox == 0, "INVARIANT VIOLATED"
print("all invariants hold")