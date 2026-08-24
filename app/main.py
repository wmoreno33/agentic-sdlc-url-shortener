from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.redirect import router as redirect_router
from app.api.v1.urls import router as urls_router
from app.core.config import settings
from app.core.database import Base, engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok"}


app.include_router(urls_router)
app.include_router(redirect_router)
