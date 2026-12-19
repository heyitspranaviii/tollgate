import hmac, hashlib, json, httpx

URL = "http://localhost:8000/webhooks/razorpay"
body = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {
    "order_id": "order_test", "id": "pay_1"}}}}).encode()
sig = hmac.new(b"dev-secret", body, hashlib.sha256).hexdigest()
h = {"x-razorpay-signature": sig, "x-razorpay-event-id": "evt_test_1",
     "content-type": "application/json"}

print("first :", httpx.post(URL, content=body, headers=h).json())
print("second:", httpx.post(URL, content=body, headers=h).json())
h["x-razorpay-signature"] = "bad"
print("badsig:", httpx.post(URL, content=body, headers=h).status_code)