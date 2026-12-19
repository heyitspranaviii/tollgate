from fastapi import FastAPI
from app.api.webhooks import router

app = FastAPI()
app.include_router(router)