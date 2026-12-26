import os
import psycopg
from app.config import DATABASE_URL
from app.domain.events import make_event
from app.ingestion.dedup import r
from app.ingestion.publisher import publish

AFTER_S = int(os.getenv("REAPER_AFTER_S", "30"))
MAX_TRIES = int(os.getenv("REAPER_MAX_TRIES", "3"))

pg = psycopg.connect(DATABASE_URL, autocommit=True)


def run_once():
    """Republish events stored but never processed. Returns how many were republished."""
    stuck = pg.execute(
        """SELECT provider, event_id, order_id, kind FROM webhook_events
           WHERE status = 'received' AND received_at < now() - make_interval(secs => %s)
           ORDER BY received_at LIMIT 100""", (AFTER_S,)).fetchall()
    republished = 0
    for provider, event_id, order_id, kind in stuck:
        tries = r.hincrby("reaper_tries", f"{provider}:{event_id}", 1)
        if tries > MAX_TRIES:
            continue                      # still stuck after retries: left for the agent
        publish(make_event(provider, event_id, order_id, kind, {"source": "reaper"}))
        republished += 1
    return republished