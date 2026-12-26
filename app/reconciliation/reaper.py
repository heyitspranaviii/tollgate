import os
import psycopg
from app.config import DATABASE_URL
from app.domain.events import make_event
from app.ingestion.publisher import publish
from app.observability.metrics import incr

AFTER_S = int(os.getenv("REAPER_AFTER_S", "30"))
MAX_TRIES = int(os.getenv("REAPER_MAX_TRIES", "3"))

pg = psycopg.connect(DATABASE_URL, autocommit=True)

def run_once():
    """Republish events stored but never processed. Returns how many were republished.
    Events that used up their tries drop out of the query and are left for the agent."""
    stuck = pg.execute(
        """UPDATE webhook_events SET reaper_tries = reaper_tries + 1
           WHERE (provider, event_id) IN (
               SELECT provider, event_id FROM webhook_events
               WHERE status = 'received' AND reaper_tries < %s
                 AND received_at < now() - make_interval(secs => %s)
               ORDER BY received_at LIMIT 100)
           RETURNING provider, event_id, order_id, kind""", (MAX_TRIES, AFTER_S)).fetchall()
    for provider, event_id, order_id, kind in stuck:
        publish(make_event(provider, event_id, order_id, kind, {"source": "reaper"}))
        if stuck:
            incr("reaper_republished", len(stuck))
    return len(stuck)