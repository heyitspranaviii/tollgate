import json
from app.ingestion.dedup import r

def list_orders():
    raw = r.hgetall("provider_truth")
    return {oid: json.loads(v) for oid, v in raw.items()}