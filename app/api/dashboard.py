import os, subprocess, sys
from typing import Literal
import psycopg
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.config import DATABASE_URL, STREAM, GROUP
from app.ingestion.dedup import r
from app.observability.metrics import snapshot

router = APIRouter(prefix="/api")
pg = psycopg.connect(DATABASE_URL, autocommit=True)

# The chaos, plant-faults and reset endpoints exist for demos only.
DEMO = os.getenv("DEMO_MODE", "1") == "1"


def need_demo():
    if not DEMO:
        raise HTTPException(403, "demo endpoints are disabled")


def rows(sql, args=()):
    cur = pg.execute(sql, args)
    cols = [c.name for c in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def one(sql):
    return pg.execute(sql).fetchone()[0]


@router.get("/summary")
def summary():
    try:
        g = [x for x in r.xinfo_groups(STREAM) if x["name"] == GROUP][0]
        backlog = (g.get("lag") or 0) + g["pending"]
    except Exception:
        backlog = 0
    return {
        "orders_by_state": {x["state"]: x["n"] for x in rows(
            "SELECT state, count(*) AS n FROM orders GROUP BY state ORDER BY state")},
        "events_by_outcome": {x["status"]: x["n"] for x in rows(
            "SELECT status, count(*) AS n FROM webhook_events GROUP BY status ORDER BY status")},
        "backlog": backlog,
        "outbox_pending": one("SELECT count(*) FROM outbox WHERE done = false"),
        "fulfilments": one("SELECT count(*) FROM fulfilments"),
        "fulfilment_gap": one("""SELECT count(*) FROM orders o WHERE o.state = 'CAPTURED'
                                 AND NOT EXISTS (SELECT 1 FROM fulfilments f WHERE f.order_id = o.order_id)"""),
        "dlq": r.xlen("webhooks:dlq"),
        "mismatches_open": one("SELECT count(*) FROM mismatches WHERE NOT resolved"),
        "proposals_pending": one("SELECT count(*) FROM proposals WHERE status = 'pending'"),
        "metrics": snapshot(),
    }


@router.get("/orders/{order_id}")
def timeline(order_id: str):
    order = rows("SELECT order_id, state, updated_at FROM orders WHERE order_id = %s", (order_id,))
    if not order:
        raise HTTPException(404, "order not found")
    return {
        "order": order[0],
        "events": rows("""SELECT provider, event_id, kind, status, received_at FROM webhook_events
                          WHERE order_id = %s ORDER BY received_at""", (order_id,)),
        "outbox": rows("SELECT id, kind, done, created_at FROM outbox WHERE order_id = %s", (order_id,)),
        "fulfilments": rows("SELECT idempotency_key FROM fulfilments WHERE order_id = %s", (order_id,)),
    }


class ChaosRequest(BaseModel):
    orders: int = Field(200, ge=1, le=3000)
    drop: float = Field(0.1, ge=0, le=0.5)
    provider: Literal["razorpay", "cashfree", "mixed"] = "mixed"


@router.post("/chaos")
def run_chaos(req: ChaosRequest):
    need_demo()
    subprocess.Popen([sys.executable, "-m", "chaos.mock_provider.cli",
                      str(req.orders), str(req.drop), req.provider],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {"started": True}


@router.post("/plant-faults")
def plant_faults():
    need_demo()
    subprocess.run([sys.executable, "-m", "chaos.inject_faults", "2"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    return {"planted": True}


@router.post("/reset")
def reset():
    need_demo()
    pg.execute("TRUNCATE orders, webhook_events, outbox, fulfilments, mismatches, proposals, agent_runs")
    for pattern in ("seen:*", "metrics:*", "lock:*", "agent:fp:*"):
        for key in r.scan_iter(pattern):
            r.delete(key)
    r.delete("provider_truth", "retries")
    return {"reset": True}