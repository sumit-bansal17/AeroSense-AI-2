from contextlib import asynccontextmanager
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router
from .database.store import initialize


@asynccontextmanager
async def lifespan(app):
    initialize()
    yield


app = FastAPI(title="AeroSense AI", version="1.0.0", lifespan=lifespan)
origins = [origin.strip() for origin in os.getenv(
    "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins,
                   allow_origin_regex=r"https://aerosense-ai(?:-[a-z0-9-]+)?\.vercel\.app",
                   allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["*"])
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def root():
    return health()
