"""Pure ASGI middleware that validates and propagates X-Request-ID and renders safe 500s."""

from __future__ import annotations

import logging
from contextvars import ContextVar
from uuid import UUID, uuid4

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.schemas.common import ErrorBody, ErrorEnvelope

logger = logging.getLogger(__name__)

request_id_var: ContextVar[str] = ContextVar("request_id", default="")


def _parse_canonical_uuid(raw: str) -> str | None:
    """Return canonical lowercase 36-char UUID if valid, otherwise None."""
    if len(raw) != 36:
        return None
    try:
        parsed = UUID(raw)
    except ValueError:
        return None
    canonical = str(parsed)
    if canonical != raw.lower():
        return None
    return canonical


def _internal_error_response(request_id: str) -> JSONResponse:
    """Build the fixed 500 envelope; nothing from the exception reaches the client (API-R9)."""
    from app.errors import INTERNAL_ERROR, INTERNAL_ERROR_MESSAGE

    envelope = ErrorEnvelope(
        error=ErrorBody(
            code=INTERNAL_ERROR,
            message=INTERNAL_ERROR_MESSAGE,
            details={},
            request_id=UUID(request_id),
        )
    )
    return JSONResponse(status_code=500, content=envelope.model_dump(mode="json"))


async def _run_and_catch(app: ASGIApp, scope: Scope, receive: Receive, send: Send) -> None:
    """Run ``app``; turn an exception raised before the response starts into a 500 envelope."""
    response_started = False

    async def tracking_send(message: Message) -> None:
        nonlocal response_started
        if message["type"] == "http.response.start":
            response_started = True
        await send(message)

    try:
        await app(scope, receive, tracking_send)
    except Exception:
        request_id = request_id_var.get() or str(uuid4())
        logger.exception("Unhandled exception while processing request %s", request_id)
        if response_started:
            raise
        await _internal_error_response(request_id)(scope, receive, send)


class UnhandledErrorMiddleware:
    """Innermost user middleware: renders unhandled exceptions as the 500 envelope.

    It sits inside ``CORSMiddleware`` so a 500 sent to an allowed browser origin still carries
    the CORS grant, letting the client read the error and its request ID.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        await _run_and_catch(self.app, scope, receive, send)


class RequestIdMiddleware:
    """Outermost ASGI middleware ensuring every HTTP response has X-Request-ID.

    It also catches exceptions as a backstop in case one escapes ``UnhandledErrorMiddleware``
    (for example, from CORS handling itself).
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming: str | None = None
        for name, value in scope.get("headers", ()):
            if name.lower() == b"x-request-id":
                incoming = value.decode("latin-1")
                break

        request_id = (_parse_canonical_uuid(incoming) if incoming is not None else None) or str(
            uuid4()
        )
        token = request_id_var.set(request_id)

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
            await send(message)

        try:
            await _run_and_catch(self.app, scope, receive, send_with_request_id)
        finally:
            request_id_var.reset(token)
