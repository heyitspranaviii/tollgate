import json
from app.ingestion.dedup import r

KEEP = ("cause", "explanation", "action", "kind")


def get_cached(fingerprint):
    v = r.get(f"agent:fp:{fingerprint}")
    return json.loads(v) if v else None


def put_cached(fingerprint, diag, ttl_s=86400):
    r.set(f"agent:fp:{fingerprint}", json.dumps({k: diag[k] for k in KEEP if k in diag}), ex=ttl_s)