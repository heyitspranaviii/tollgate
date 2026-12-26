import base64, hmac, hashlib, json
from app.config import CASHFREE_SECRET
from app.domain.events import make_event

KINDS = {
    "PAYMENT_SUCCESS_WEBHOOK": "captured",
    "PAYMENT_FAILED_WEBHOOK": "failed",
}


def verify(raw_body: bytes, headers) -> bool:
    sig = headers.get("x-webhook-signature", "")
    ts = headers.get("x-webhook-timestamp", "")
    if not sig or not ts:
        return False
    digest = hmac.new(CASHFREE_SECRET.encode(), ts.encode() + raw_body, hashlib.sha256).digest()
    return hmac.compare_digest(base64.b64encode(digest).decode(), sig)


def to_normalized(raw_body: bytes, headers):
    data = json.loads(raw_body)
    kind = KINDS.get(data.get("type"))
    if kind is None:
        return None                      # unknown or irrelevant event type
    order_id = data["data"]["order"]["order_id"]
    payment_id = data["data"].get("payment", {}).get("cf_payment_id", order_id)
    # Cashfree sends no event id, so build a stable one: a retry of the same event gets the same id
    return make_event("cashfree", f"{data['type']}:{payment_id}", order_id, kind, data)