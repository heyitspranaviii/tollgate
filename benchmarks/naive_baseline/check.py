import sys, psycopg
from app.config import DATABASE_URL

pg = psycopg.connect(DATABASE_URL)
n = int(sys.argv[1]) if len(sys.argv) > 1 else 1000

def one(sql):
    return pg.execute(sql).fetchone()[0]

orders = one("SELECT count(*) FROM naive_orders")
wrong = one("SELECT count(*) FROM naive_orders WHERE state <> 'CAPTURED'")
fulfilled = one("SELECT count(DISTINCT order_id) FROM naive_fulfilments")
double = one("""SELECT count(*) FROM (SELECT order_id FROM naive_fulfilments
                GROUP BY order_id HAVING count(*) > 1) t""")
calls = one("SELECT count(*) FROM naive_fulfilments")

print(f"orders={orders}/{n}  wrong_state={wrong}  fulfilled_once_or_more={fulfilled}  "
      f"double_fulfilled={double}  total_fulfil_calls={calls}")