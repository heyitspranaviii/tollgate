from fastapi import APIRouter, Request, HTTPException
from app.providers.registry import PROVIDERS
from app.ingestion.dedup import is_duplicate
from app.ingestion.publisher import publish
from app.observability.metrics import incr

router = APIRouter()

@router.post("/webhooks/{provider}")
async def receive(provider: str, request: Request):
    mod = PROVIDERS.get(provider)
    if mod is None:
        raise HTTPException(404)
    raw = await request.body()
    if not mod.verify(raw, request.headers):
        incr("rejected_bad_signature")
        raise HTTPException(401, "bad signature")
    event = mod.to_normalized(raw, request.headers)
    if event is None:
        return {"status": "ignored_unknown_type"}
    if is_duplicate(event):
        incr("duplicates_dropped")
        return {"status": "duplicate"}
    publish(event)
    incr("accepted")
    return {"status": "accepted"}