import json
from app.ingestion.dedup import r
from app.config import STREAM

def publish(event):
    r.xadd(STREAM, {"data": json.dumps(event)})