import json
from app.ingestion.dedup import r

def list_orders():
    raw = r.hgetall("provider_truth")
    return {oid: json.loads(v) for oid, v in raw.items()}

def get_order(order_id):
    v = r.hget("provider_truth", order_id)
    return json.loads(v) if v else None