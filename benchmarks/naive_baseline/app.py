import hmac, hashlib, json
import psycopg
from fastapi import FastAPI, Request, HTTPException

pg = psycopg.connect("postgresql://pwg:pwg@localhost:5432/pwg", autocommit=True)
app = FastAPI()

STATE = {"payment.authorized": "AUTHORIZED", "payment.captured": "CAPTURED",
         "payment.failed": "FAILED", "refund.processed": "REFUNDED"}

@app.post("/webhooks/razorpay")
async def hook(request: Request):
    raw = await request.body()
    sig = hmac.new(b"dev-secret", raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, request.headers.get("x-razorpay-signature", "")):
        raise HTTPException(401)
    data = json.loads(raw)
    state = STATE.get(data["event"])
    if state is None:
        return {"ok": True}
    order_id = data["payload"]["payment"]["entity"]["order_id"]
    # last write wins: no dedup, no ordering, no idempotency
    pg.execute("""INSERT INTO naive_orders (order_id, state) VALUES (%s, %s)
                  ON CONFLICT (order_id) DO UPDATE SET state = EXCLUDED.state""",
               (order_id, state))
    if state == "CAPTURED":
        pg.execute("INSERT INTO naive_fulfilments (order_id) VALUES (%s)", (order_id,))
    return {"ok": True}