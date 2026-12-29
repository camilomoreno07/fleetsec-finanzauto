"""JSON logs without personal data (V-08)."""

import json
import logging
import sys
from collections.abc import Mapping
from contextvars import ContextVar
from datetime import UTC, datetime
from time import perf_counter
from uuid import uuid4

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.security.redaction import redact, redact_query, redact_text

REQUEST_ID: ContextVar[str | None] = ContextVar("request_id", default=None)

STANDARD_FIELDS = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "color_message"}
# Internal values that look like an ID number, such as an IP or a large user_id.
TECHNICAL_FIELDS = {"client_ip", "user_id", "driver_id", "status", "duration_ms"}

logger = logging.getLogger(__name__)


class JsonFormatter(logging.Formatter):
    """Redacts in the last step before writing, so it also covers third-party libraries."""

    def format(self, record: logging.LogRecord) -> str:
        fields = {key: value for key, value in vars(record).items() if key not in STANDARD_FIELDS}
        technical = {key: fields.pop(key) for key in TECHNICAL_FIELDS & fields.keys()}
        query = fields.pop("query", None)

        entry = {
            **redact(fields),
            **technical,
            "timestamp": datetime.fromtimestamp(record.created, UTC)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z"),
            "level": record.levelname,
            "event": redact_text(self._message(record)),
            "request_id": REQUEST_ID.get(),
        }
        if query is not None:
            entry["query"] = redact_query(str(query))
        if record.exc_info:
            entry["exception"] = redact_text(self.formatException(record.exc_info))
        if record.stack_info:
            entry["stack"] = redact_text(record.stack_info)
        return json.dumps(entry, default=str)

    @staticmethod
    def _message(record: logging.LogRecord) -> str:
        # Named arguments lose their name once formatted, so they are redacted before.
        args = redact(record.args) if isinstance(record.args, Mapping) else record.args
        try:
            return str(record.msg) % args if args else str(record.msg)
        except (TypeError, ValueError, KeyError):
            return str(record.msg)


def configure_logging() -> None:
    # When a handler fails, logging prints the raw record to stderr. That would skip redaction.
    logging.raiseExceptions = False

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)

    # Uvicorn installs its own handlers, which would write exceptions without redaction.
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True
    # RequestLogMiddleware replaces the access log.
    logging.getLogger("uvicorn.access").disabled = True


class RequestLogMiddleware:
    """Writes one line per request and assigns its request_id."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Not reset at the end: the error handler and Uvicorn run later and need the same ID.
        REQUEST_ID.set(str(uuid4()))
        # Shared with request.state, where authentication will store user_id.
        state = scope.setdefault("state", {})
        started = perf_counter()
        status = 500
        error: Exception | None = None

        async def send_and_keep_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_and_keep_status)
        except Exception as exc:
            error = exc
            raise
        finally:
            route = scope.get("route")
            client = scope.get("client")
            logger.log(
                logging.ERROR if error else logging.INFO,
                "http_request",
                exc_info=error,
                extra={
                    "method": scope["method"],
                    # The template keeps path parameters out of the log.
                    "route": getattr(route, "path", scope["path"]),
                    "query": scope["query_string"].decode("latin-1"),
                    "status": status,
                    "client_ip": client[0] if client else None,
                    "user_id": state.get("user_id"),
                    "duration_ms": round((perf_counter() - started) * 1000),
                },
            )
