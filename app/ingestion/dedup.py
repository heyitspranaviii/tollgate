import redis
import psycopg
from psycopg.types.json import Jsonb
from app.config import REDIS_URL, DATABASE_URL

r = redis.Redis.from_url(REDIS_URL, decode_responses=True)
pg = psycopg.connect(DATABASE_URL, autocommit=True)

def is_duplicate(event) -> bool:
    key = f"seen:{event['provider']}:{event['event_id']}"
    if not r.set(key, 1, nx=True, ex=86400):      # Redis fast path
        return True
    cur = pg.execute(                             # Postgres is the truth
        """INSERT INTO webhook_events (provider, event_id, order_id, kind, payload)
           VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING""",
        (event["provider"], event["event_id"], event["order_id"],
         event["kind"], Jsonb(event["payload"])),
    )
    return cur.rowcount == 0