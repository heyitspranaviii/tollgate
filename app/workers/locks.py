import uuid
from app.ingestion.dedup import r

_RELEASE = r.register_script("""
if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end
""")

def acquire(order_id, ttl_ms=10000):
    token = uuid.uuid4().hex
    ok = r.set(f"lock:{order_id}", token, nx=True, px=ttl_ms)
    return token if ok else None

def release(order_id, token):
    _RELEASE(keys=[f"lock:{order_id}"], args=[token])