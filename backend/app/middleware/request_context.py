import logging
import time

from contextvars import ContextVar
from uuid import uuid4

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from fastapi import Request
from fastapi.responses import JSONResponse
logger = logging.getLogger("app.http")

request_id_context: ContextVar[str | None] = ContextVar(
    "request_id",
    default=None,
)

class RequestContextMiddleware:

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid4().hex

        scope.setdefault("state", {})
        scope["state"]["request_id"] = request_id

        token = request_id_context.set(request_id)

        started = time.perf_counter()
        status_code = 500

        async def send_wrapper(message: Message):
            nonlocal status_code

            if message["type"] == "http.response.start":
                status_code = message["status"]

                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id

            await send(message)

        try:
            await self.app(
                scope,
                receive,
                send_wrapper,
            )

        finally:
            duration_ms = round(
                (time.perf_counter() - started) * 1000,
                2,
            )

            route = getattr(
                scope.get("route"),
                "path",
                "unmatched",
            )

            try:
                logger.info(
                    "HTTP request completed",
                    extra={
                        "request_id": request_id,
                        "http_method": scope["method"],
                        "route": route,
                        "status_code": status_code,
                        "duration_ms": duration_ms,
                    },
                )
            finally:
                request_id_context.reset(token)
async def unexpected_error_handler(
    request: Request,
    exc: Exception,
):
    request_id = (
        getattr(request.state, "request_id", None)
        or uuid4().hex
    )

    logger.error(
        "Unhandled server error",
        extra={
            "request_id": request_id,
            "error_type": type(exc).__name__,
            "status_code": 500,
        },
    )

    return JSONResponse(
        status_code=500,
        content={
            "detail": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected error occurred.",
                "request_id": request_id,
            }
        },
        headers={
            "X-Request-ID": request_id
        },
    )