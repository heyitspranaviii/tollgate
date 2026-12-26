import json
import pytest

try:
    from app.ingestion.dedup import r, pg
except Exception:
    pytest.skip("Postgres and Redis must be running", allow_module_level=True)

from app.domain.events import make_event
from app.workers.processor import process
from app.workers import reclaim as reclaim_mod
from app.reconciliation import reaper


def clean():
    pg.execute("DELETE FROM outbox WHERE order_id LIKE 'it_%'")
    pg.execute("DELETE FROM webhook_events WHERE order_id LIKE 'it_%'")
    pg.execute("DELETE FROM orders WHERE order_id LIKE 'it_%'")
    for k in r.hkeys("reaper_tries"):
        if k.startswith("razorpay:evt_it_"):
            r.hdel("reaper_tries", k)
    for msg_id, f in r.xrevrange("webhooks", count=500):
        if '"order_id": "it_' in f.get("data", ""):
            r.xdel("webhooks", msg_id)


@pytest.fixture(autouse=True)
def fresh():
    clean()
    yield
    clean()


def store(order_id, kind, age="5 minutes"):
    event_id = f"evt_{order_id}"
    pg.execute("""INSERT INTO webhook_events (provider, event_id, order_id, kind, payload, status, received_at)
                  VALUES ('razorpay', %s, %s, %s, '{}'::jsonb, 'received', now() - %s::interval)""",
               (event_id, order_id, kind, age))
    return make_event("razorpay", event_id, order_id, kind, {})


def state_of(order_id):
    row = pg.execute("SELECT state FROM orders WHERE order_id = %s", (order_id,)).fetchone()
    return row[0] if row else None


def status_of(event_id):
    return pg.execute("SELECT status FROM webhook_events WHERE event_id = %s", (event_id,)).fetchone()[0]


def test_processing_the_same_event_twice_changes_nothing():
    ev = store("it_dup", "captured")
    assert process(ev) == "apply"
    assert process(ev) == "ignore"
    outbox = pg.execute("SELECT count(*) FROM outbox WHERE order_id = 'it_dup'").fetchone()[0]
    assert (state_of("it_dup"), status_of("evt_it_dup"), outbox) == ("CAPTURED", "applied", 1)


def test_reaper_republishes_a_stuck_event_and_processing_it_finishes_the_job():
    store("it_stuck", "captured")
    assert reaper.run_once() >= 1
    published = [json.loads(f["data"]) for _, f in r.xrevrange("webhooks", count=500)]
    mine = [e for e in published if e["order_id"] == "it_stuck"]
    assert mine, "the reaper did not publish the stuck event"
    process(mine[0])
    assert (state_of("it_stuck"), status_of("evt_it_stuck")) == ("CAPTURED", "applied")


def test_reaper_gives_up_after_max_tries_and_leaves_it_for_the_agent():
    store("it_giveup", "captured")
    for _ in range(reaper.MAX_TRIES):
        reaper.run_once()
    count_before = sum(1 for _, f in r.xrevrange("webhooks", count=500)
                       if '"order_id": "it_giveup"' in f["data"])
    reaper.run_once()
    count_after = sum(1 for _, f in r.xrevrange("webhooks", count=500)
                      if '"order_id": "it_giveup"' in f["data"])
    assert count_before == reaper.MAX_TRIES and count_after == count_before


def test_message_from_a_crashed_worker_is_reclaimed(monkeypatch):
    stream, group = "test:webhooks", "test-workers"
    monkeypatch.setattr(reclaim_mod, "STREAM", stream)
    monkeypatch.setattr(reclaim_mod, "GROUP", group)
    r.delete(stream)
    r.xgroup_create(stream, group, id="0", mkstream=True)
    try:
        ev = store("it_crash", "captured")
        r.xadd(stream, {"data": json.dumps(ev)})

        # worker A reads the message and "crashes" before acking it
        assert r.xreadgroup(group, "dead-worker", {stream: ">"}, count=1)
        assert r.xpending(stream, group)["pending"] == 1

        # worker B takes over and finishes the job
        claimed = reclaim_mod.reclaim("alive-worker", min_idle_ms=0)
        assert len(claimed) == 1
        msg_id, fields = claimed[0]
        process(json.loads(fields["data"]))
        r.xack(stream, group, msg_id)

        assert r.xpending(stream, group)["pending"] == 0
        assert state_of("it_crash") == "CAPTURED"
    finally:
        r.delete(stream)