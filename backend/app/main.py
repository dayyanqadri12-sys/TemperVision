from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import models
from .database import Base, engine
from .routes.auth import router as auth_router
from .routes.analyses import router as analyses_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Keep zero-configuration SQLite development convenient. PostgreSQL schema
    # changes are applied explicitly with Alembic before the API is started.
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="TamperVision API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    # Vite selects the next available port when its preferred port is busy.
    # Accept local development origins without opening CORS to remote websites.
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)
app.include_router(analyses_router)


@app.get("/")
def read_root() -> dict[str, str]:
    return {"message": "TamperVision API is running"}


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "healthy"}
