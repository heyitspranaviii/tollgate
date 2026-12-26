from fastapi import FastAPI
from app.api.webhooks import router as webhooks
from app.api.dashboard import router as dashboard
from app.api.agent import router as agent
from fastapi.staticfiles import StaticFiles

app = FastAPI()
app.include_router(webhooks)
app.include_router(dashboard)
app.include_router(agent)
app.mount("/", StaticFiles(directory="dashboard", html=True), name="dashboard")