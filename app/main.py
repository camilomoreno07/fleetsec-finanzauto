import json
import os
from collections.abc import AsyncIterator
from contextlib import ExitStack, asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from sqlalchemy import URL, create_engine, text

from app.api import (
    admin,
    auth,
    docs,
    documents,
    drivers,
    integrations,
    internal,
    telemetry,
    users,
    vehicles,
)
from app.models import Base
from app.security.logs import REQUEST_ID, RequestLogMiddleware, configure_logging
from app.security.rate_limit import LoginLimits
from app.seed import seed, seed_documents


def required(name: str, minimum: int = 1) -> str:
    value = os.getenv(name, "")
    if len(value.strip().encode()) < minimum:
        raise RuntimeError(f"Missing or invalid configuration: {name}")
    return value


def login_limit(name: str, default: int) -> int:
    # The range leaves no value that turns the limit off.
    value = os.getenv(name, str(default))
    if not value.isdecimal() or not 1 <= int(value) <= 100:
        raise RuntimeError(f"Missing or invalid configuration: {name}")
    return int(value)


def create_app() -> FastAPI:
    configure_logging()
    password = required("APP_DB_PASSWORD")
    jwt_key = required("APP_JWT_SECRET", 32)
    export_key = required("APP_EXPORT_KEY", 32)
    login_limits = LoginLimits(
        per_account=login_limit("APP_LOGIN_ACCOUNT_LIMIT", 5),
        per_ip=login_limit("APP_LOGIN_IP_LIMIT", 20),
    )
    seed_demo = os.getenv("APP_SEED_DEMO") == "1"
    demo_password = required("APP_DEMO_PASSWORD", 12) if seed_demo else None
    url = URL.create(
        "postgresql+psycopg", username="app_user", password=password, host="db", database="fleetsec"
    )
    engine = create_engine(url, hide_parameters=True, pool_pre_ping=True)

    @asynccontextmanager
    async def lifespan(api: FastAPI) -> AsyncIterator[None]:
        with ExitStack() as stack:
            stack.callback(engine.dispose)
            Base.metadata.create_all(engine)
            if demo_password:
                seed(engine, demo_password)
                root = Path(stack.enter_context(TemporaryDirectory(prefix="fleetsec-docs-")))
                seed_documents(root)
            else:
                root = Path(os.getenv("APP_DOCUMENTS_DIR", "/srv/documents"))
            api.state.documents_dir = root
            yield

    api = FastAPI(title="FleetSec", lifespan=lifespan, docs_url=None, redoc_url=None)
    api.state.engine = engine
    api.state.partner_hosts = integrations.configured_hosts("OUTBOUND_ALLOWED_HOSTS")
    api.state.demo_hosts = (
        integrations.configured_hosts("OUTBOUND_DEMO_HOSTS") if seed_demo else set()
    )
    api.state.jwt_key = jwt_key
    api.state.export_key = export_key
    api.state.login_limits = login_limits
    api.add_middleware(RequestLogMiddleware)
    api.include_router(auth.router)
    api.include_router(users.router)
    api.include_router(drivers.router)
    api.include_router(admin.router)
    api.include_router(internal.router)
    api.include_router(integrations.router)
    api.include_router(vehicles.router)
    api.include_router(documents.router)
    api.include_router(telemetry.router)
    api.include_router(docs.router)

    @api.get("/health")
    def health() -> dict[str, str]:
        with engine.connect() as db:
            db.execute(text("SELECT 1"))
        return {"status": "ok"}

    @api.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError) -> Response:
        # The default answer repeats the rejected data, and fails if it is not valid Unicode.
        errors = [{key: error[key] for key in ("type", "loc", "msg")} for error in exc.errors()]
        return Response(json.dumps({"detail": errors}), 422, media_type="application/json")

    @api.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": REQUEST_ID.get()},
        )

    return api
