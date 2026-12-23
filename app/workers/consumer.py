import json, sys, time, uuid
import redis
import os
from app.ingestion.dedup import r
from app.config import STREAM, GROUP
from app.workers import locks
from app.workers.processor import process
from app.workers.reclaim import reclaim
from app.workers.dlq import send_to_dlq

MAX_TRIES = 5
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
        time.sleep(float(os.getenv("WORK_MS","0"))/1000)
        process(event)
        r.xack(STREAM, GROUP, msg_id)          # ack only after commit
        r.hdel("retries", msg_id)
    except Exception as e:
        tries = r.hincrby("retries", msg_id, 1)
        print(f"error (try {tries}) {msg_id}: {e}", file=sys.stderr)
        if tries >= MAX_TRIES:
            send_to_dlq(msg_id, fields, e)
        else:
            time.sleep(0.5)                    # avoid a tight retry loop
    finally:
        locks.release(event["order_id"], token)


print(f"{consumer} started", flush=True)
last_reclaim = 0
while True:
    # 1) retry anything this worker left pending, 2) read new messages
    for start in ("0", ">"):
        resp = r.xreadgroup(GROUP, consumer, {STREAM: start}, count=10,
                            block=1000 if start == ">" else None)
        for _, messages in resp:
            for msg_id, fields in messages:
                handle(msg_id, fields)

    # 3) every 10s, take over messages from crashed workers
    if time.time() - last_reclaim > 10:
        last_reclaim = time.time()
        for msg_id, fields in reclaim(consumer):
            print(f"reclaimed {msg_id}", flush=True)
            handle(msg_id, fields)