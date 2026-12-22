import hmac, hashlib, json, random, sys, time, httpx
import redis
from app.config import REDIS_URL
import os
SECRET = "dev-secret"
URL = os.getenv("TARGET_URL", "http://localhost:8000/webhooks/razorpay")
N = int(sys.argv[1]) if len(sys.argv) > 1 else 500
DROP = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
DUP, REORDER = 0.2, 0.2

r = redis.Redis.from_url(REDIS_URL,decode_responses = True)


def sign(body: bytes) -> str:
    return hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()

def make(order_id, event, n):
    body = json.dumps({"event": event, "payload": {"payment": {"entity": {
        "order_id": order_id, "id": f"pay_{order_id}"}}}}).encode()
    return body, {"x-razorpay-signature": sign(body),
                  "x-razorpay-event-id": f"evt_{order_id}_{n}",
                  "content-type": "application/json"}

events = []
truth = {}
for i in range(N):
    oid = f"order_{i}"
    events += [make(oid, "payment.authorized", 1), make(oid, "payment.captured", 2)]
    truth[oid] = json.dumps({"kind":"captured","ts":time.time()})

r.hset("provider_truth",mapping = truth)

for i in range(len(events)):               # reorder
    if random.random() < REORDER:
        j = random.randrange(len(events))
        events[i], events[j] = events[j], events[i]

events += [e for e in events if random.random() < DUP]            # duplicates
total = len(events)
events = [e for e in events if random.random() >= DROP]           # drops

with httpx.Client() as c:
    for body, headers in events:
        c.post(URL, content=body, headers=headers)
print(f"{N} orders, {total} events generated, {total - len(events)} dropped, {len(events)} sent")