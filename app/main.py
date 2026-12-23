from fastapi import FastAPI
from app.api.webhooks import router
from app.api.agent import router as agent

app = FastAPI()
app.include_router(router)
app.include_router(agent)