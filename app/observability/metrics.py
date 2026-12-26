from app.ingestion.dedup import r


def incr(name, n=1):
    r.incrby(f"metrics:{name}", n)


def snapshot():
    return {k.split(":", 1)[1]: int(r.get(k) or 0) for k in r.scan_iter("metrics:*")}