import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import URL, create_engine, text

from app.models import Base
from app.seed import seed


def required(name: str, minimum: int = 1) -> str:
    value = os.getenv(name, "")
    if len(value.strip().encode()) < minimum:
        raise RuntimeError(f"Missing or invalid configuration: {name}")
    return value


def create_app() -> FastAPI:
    password = required("APP_DB_PASSWORD")
    required("APP_JWT_SECRET", 32)
    required("APP_EXPORT_KEY")
    url = URL.create(
        "postgresql+psycopg", username="app_user", password=password, host="db", database="fleetsec"
    )
    engine = create_engine(url, hide_parameters=True, pool_pre_ping=True)

    @asynccontextmanager
    async def lifespan(api: FastAPI) -> AsyncIterator[None]:
        try:
            Base.metadata.create_all(engine)
            if os.getenv("APP_SEED_DEMO") == "1":
                seed(engine)
            yield
        finally:
            engine.dispose()

    api = FastAPI(title="FleetSec", lifespan=lifespan)
    api.state.engine = engine

    @api.get("/health")
    def health() -> dict[str, str]:
        with engine.connect() as db:
            db.execute(text("SELECT 1"))
        return {"status": "ok"}

    @api.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": str(uuid4())},
        )

    return api
