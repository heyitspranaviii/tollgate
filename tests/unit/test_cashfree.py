import base64, hmac, hashlib, json
from app.providers import cashfree
from app.config import CASHFREE_SECRET


def body(kind="PAYMENT_SUCCESS_WEBHOOK"):
    return json.dumps({"type": kind, "data": {"order": {"order_id": "o1"},
                                              "payment": {"cf_payment_id": "cf9"}}}).encode()


def sign(raw, ts="1700000000000"):
    digest = hmac.new(CASHFREE_SECRET.encode(), ts.encode() + raw, hashlib.sha256).digest()
    return {"x-webhook-signature": base64.b64encode(digest).decode(), "x-webhook-timestamp": ts}


def test_valid_signature_passes():
    raw = body()
    assert cashfree.verify(raw, sign(raw))


def test_tampered_body_fails():
    raw = body()
    assert not cashfree.verify(raw + b" ", sign(raw))


def test_timestamp_is_part_of_the_signature():
    raw = body()
    headers = sign(raw)
    headers["x-webhook-timestamp"] = "1700000000001"
    assert not cashfree.verify(raw, headers)


def test_missing_headers_fail():
    assert not cashfree.verify(body(), {})


def test_success_is_normalized_with_a_stable_event_id():
    a = cashfree.to_normalized(body(), {})
    b = cashfree.to_normalized(body(), {})
    assert (a["kind"], a["order_id"]) == ("captured", "o1")
    assert a["event_id"] == b["event_id"]          # a retry dedups


def test_unknown_event_type_is_not_processed():
    assert cashfree.to_normalized(body("PAYMENT_USER_DROPPED_WEBHOOK"), {}) is None