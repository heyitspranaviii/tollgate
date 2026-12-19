import json, sys, time, uuid
import redis
from app.ingestion.dedup import r
from app.config import STREAM, GROUP
from app.workers import locks
from app.workers.processor import process

consumer = f"worker-{uuid.uuid4().hex[:6]}"

try:
    r.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
except redis.ResponseError:
    pass  # group already exists


def handle(msg_id, fields):
    event = json.loads(fields["data"])
    token = None
    for _ in range(100):                       # wait up to ~5s for the order lock
        token = locks.acquire(event["order_id"])
        if token:
            break
        time.sleep(0.05)
    if token is None:
        return                                 # stays pending, retried next loop
    try:
        process(event)
        r.xack(STREAM, GROUP, msg_id)          # ack only after commit
    except Exception as e:
        print("error", msg_id, e, file=sys.stderr)
    finally:
        locks.release(event["order_id"], token)


print(f"{consumer} started", flush=True)
while True:
    # first retry anything this worker left pending, then read new messages
    for start in ("0", ">"):
        resp = r.xreadgroup(GROUP, consumer, {STREAM: start}, count=10,
                            block=1000 if start == ">" else None)
        for _, messages in resp:
            for msg_id, fields in messages:
                handle(msg_id, fields)