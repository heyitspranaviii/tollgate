import base64,hmac, hashlib, json, random, sys, time, httpx
import redis
from app.config import REDIS_URL, RAZORPAY_SECRET, CASHFREE_SECRET
import os
URL_RZP = os.getenv("TARGET_URL", "http://localhost:8000/webhooks/razorpay")
URL_CF = URL_RZP.replace("razorpay", "cashfree")
N = int(sys.argv[1]) if len(sys.argv) > 1 else 500
DROP = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
PROVIDER = sys.argv[3] if len(sys.argv) > 3 else "razorpay"     # razorpay | cashfree | mixed
DUP, REORDER = 0.2, 0.2

r = redis.Redis.from_url(REDIS_URL,decode_responses = True)


def razorpay(order_id, event, n):
    body = json.dumps({"event": event, "payload": {"payment": {"entity": {
        "order_id": order_id, "id": f"pay_{order_id}"}}}}).encode()
    sig = hmac.new(RAZORPAY_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return URL_RZP, body, {"x-razorpay-signature": sig, "x-razorpay-event-id": f"evt_{order_id}_{n}",
                           "content-type": "application/json"}


def cashfree(order_id):
    body = json.dumps({"type": "PAYMENT_SUCCESS_WEBHOOK", "data": {
        "order": {"order_id": order_id}, "payment": {"cf_payment_id": f"cf_{order_id}"}}}).encode()
    ts = str(int(time.time() * 1000))
    digest = hmac.new(CASHFREE_SECRET.encode(), ts.encode() + body, hashlib.sha256).digest()
    return URL_CF, body, {"x-webhook-signature": base64.b64encode(digest).decode(),
                          "x-webhook-timestamp": ts, "content-type": "application/json"}


events = []
truth = {}
for i in range(N):
    oid = f"order_{i}"
    use_cashfree = PROVIDER == "cashfree" or (PROVIDER == "mixed" and i % 2 == 1)
    if use_cashfree:
        events.append(cashfree(oid))
    else:
        events += [razorpay(oid, "payment.authorized", 1), razorpay(oid, "payment.captured", 2)]
    truth[oid] = json.dumps({"kind": "captured", "ts": time.time()})

# what the provider's API would say about each order
r.hset("provider_truth", mapping=truth)

for i in range(len(events)):               # reorder
    if random.random() < REORDER:
        j = random.randrange(len(events))
        events[i], events[j] = events[j], events[i]

events += [e for e in events if random.random() < DUP]       # duplicates
total = len(events)
events = [e for e in events if random.random() >= DROP]      # drops

with httpx.Client() as c:
    for url, body, headers in events:
        c.post(url, content=body, headers=headers)
print(f"{N} orders ({PROVIDER}), {total} events generated, {total - len(events)} dropped, {len(events)} sent")