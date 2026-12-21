import psycopg
from app.config import DATABASE_URL

# Stands in for an external system (shipping, licence email...).
# Own connection, autocommit: its effect is permanent even if the relay's transaction rolls back.
pg = psycopg.connect(DATABASE_URL, autocommit=True)

def fulfil(order_id):
    """Idempotent: returns True only the first time for this order."""
    key = f"fulfil:{order_id}"
    cur = pg.execute(
        "INSERT INTO fulfilments (idempotency_key, order_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
        (key, order_id),
    )
    return cur.rowcount == 1