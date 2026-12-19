from app.ingestion.dedup import r
from app.config import STREAM, GROUP

DLQ = "webhooks:dlq"

def send_to_dlq(msg_id, fields, error):
    r.xadd(DLQ, {"data": fields["data"], "error": str(error), "orig_id": msg_id})
    r.xack(STREAM, GROUP, msg_id)       # stop retrying the original
    r.hdel("retries", msg_id)