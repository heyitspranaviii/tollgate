import hmac, hashlib, json
from app.providers import razorpay
from app.config import RAZORPAY_SECRET


def body(event="payment.captured"):
    return json.dumps({"event": event, "payload": {"payment": {"entity": {
        "order_id": "o1", "id": "p1"}}}}).encode()


def sign(raw):
    return hmac.new(RAZORPAY_SECRET.encode(), raw, hashlib.sha256).hexdigest()


def test_valid_signature_passes():
    raw = body()
    assert razorpay.verify(raw, {"x-razorpay-signature": sign(raw)})


def test_tampered_body_fails():
    raw = body()
    assert not razorpay.verify(raw + b" ", {"x-razorpay-signature": sign(raw)})


def test_missing_signature_fails():
    assert not razorpay.verify(body(), {})


def test_event_is_normalized():
    ev = razorpay.to_normalized(body(), {"x-razorpay-event-id": "evt1"})
    assert (ev["kind"], ev["order_id"], ev["event_id"]) == ("captured", "o1", "evt1")


def test_unknown_event_type_is_not_processed():
    assert razorpay.to_normalized(body("payment.dispute.created"), {"x-razorpay-event-id": "e"}) is None