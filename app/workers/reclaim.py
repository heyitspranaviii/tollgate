from app.ingestion.dedup import r
from app.config import STREAM, GROUP

def reclaim(consumer, min_idle_ms=30000):
    """Take over messages stuck with crashed workers (idle > 30s)."""
    result = r.xautoclaim(STREAM, GROUP, consumer, min_idle_time=min_idle_ms,
                          start_id="0-0", count=50)
    return [(msg_id, fields) for msg_id, fields in result[1] if fields]