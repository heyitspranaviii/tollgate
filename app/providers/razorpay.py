import hmac, hashlib, json
from app.config import RAZORPAY_SECRET
from app.domain.events import make_event

KINDS = {
    "payment.authorized": "authorized",
    "payment.captured": "captured",
    "payment.failed": "failed",
    "refund.processed": "refunded",
}

def verify(raw_body: bytes, headers) -> bool:
    sig = headers.get("x-razorpay-signature", "")
    expected = hmac.new(RAZORPAY_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected)

def to_normalized(raw_body: bytes, headers):
    data = json.loads(raw_body)
    kind = KINDS.get(data["event"])
    if kind is None:
        return None
    entity = data["payload"]["payment"]["entity"]
    event_id = headers.get("x-razorpay-event-id") or data.get("id")
    return make_event("razorpay", event_id, entity["order_id"], kind, data)