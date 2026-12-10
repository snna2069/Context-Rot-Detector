import logging
from collections.abc import Awaitable, Callable
from hashlib import sha256

from fastapi import Depends, FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import HTTPException, RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.responses import Response
from starlette.types import Message

from app.api import analysis_router, dashboard_router, sessions_router
from app.config import get_settings
from app.counters import CounterStore, get_counter_store
from app.database import get_db
from app.errors import ConflictError, NotFoundError

settings = get_settings()

# Configure logging once, at the application entry point.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)

# Reject clearly oversized request bodies before they are parsed/validated.
# This is a transport-level backstop; individual fields also enforce their
# own, tighter size limits in the Pydantic schemas.
MAX_REQUEST_BODY_BYTES = 2_000_000
counter_store: CounterStore = get_counter_store(
    settings.redis_url, settings.environment
)


class _PayloadTooLargeError(Exception):
    """Raised when a streamed request exceeds the transport body limit."""


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def limit_request_body_size(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    content_length = request.headers.get("content-length")
    if content_length is not None and (
        not content_length.isdigit() or int(content_length) > MAX_REQUEST_BODY_BYTES
    ):
        return JSONResponse(
            status_code=413,
            content={
                "error": "payload_too_large",
                "detail": "Request body exceeds the allowed size.",
            },
        )

    received_bytes = 0
    original_receive = request.receive

    async def limited_receive() -> Message:
        nonlocal received_bytes
        message = await original_receive()
        if message["type"] == "http.request":
            received_bytes += len(message.get("body", b""))
            if received_bytes > MAX_REQUEST_BODY_BYTES:
                raise _PayloadTooLargeError
        return message

    request._receive = limited_receive
    try:
        return await call_next(request)
    except _PayloadTooLargeError:
        return JSONResponse(
            status_code=413,
            content={
                "error": "payload_too_large",
                "detail": "Request body exceeds the allowed size.",
            },
        )


@app.middleware("http")
async def limit_analysis_rate(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Bound unauthenticated-cost amplification around synchronous analysis."""
    if request.method == "POST" and request.url.path.endswith("/analyze"):
        client_host = request.client.host if request.client else "unknown"
        client_hash = sha256(client_host.encode("utf-8")).hexdigest()
        try:
            count = await run_in_threadpool(
                counter_store.increment,
                f"rate:analysis:{client_hash}",
                60,
            )
        except RedisError:
            logger.exception("Analysis rate-limit store is unavailable")
            return JSONResponse(
                status_code=503,
                content={
                    "error": "rate_limit_unavailable",
                    "detail": "The analysis rate-limit store is unavailable.",
                },
            )
        if count > settings.analysis_rate_limit_per_minute:
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": "60"},
                content={
                    "error": "analysis_rate_limit_exceeded",
                    "detail": "The analysis request limit was exceeded.",
                },
            )
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "error": "validation_error",
            "detail": "Request validation failed.",
            "details": jsonable_encoder(exc.errors()),
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    error_codes = {
        400: "bad_request",
        401: "unauthorized",
        403: "forbidden",
        404: "not_found",
        409: "conflict",
        429: "rate_limit_exceeded",
        503: "service_unavailable",
    }
    detail = exc.detail if isinstance(exc.detail, str) else jsonable_encoder(exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        headers=exc.headers,
        content={
            "error": error_codes.get(exc.status_code, "http_error"),
            "detail": detail,
        },
    )


@app.exception_handler(NotFoundError)
async def not_found_exception_handler(
    _request: Request, exc: NotFoundError
) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={"error": "not_found", "detail": str(exc)},
    )


@app.exception_handler(ConflictError)
async def conflict_exception_handler(
    _request: Request, exc: ConflictError
) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={"error": "conflict", "detail": str(exc)},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # Log with the traceback before returning the opaque 500. Previously
    # the exception was discarded entirely, so production failures left
    # no trace anywhere.
    logger.exception(
        "Unhandled exception while handling %s %s",
        request.method,
        request.url.path,
        exc_info=exc,
    )
    return JSONResponse(
        status_code=500,
        content={"error": "internal_server_error"},
    )


app.include_router(sessions_router)
app.include_router(analysis_router)
app.include_router(dashboard_router)
app.include_router(sessions_router, prefix="/v1")
app.include_router(analysis_router, prefix="/v1")
app.include_router(dashboard_router, prefix="/v1")


@app.get("/health")
@app.get("/v1/health")
def health_check(db: Session = Depends(get_db)) -> JSONResponse:
    """Liveness + database readiness.

    A static "ok" would report healthy during a total database outage,
    which makes the check useless for deciding whether this instance can
    actually serve traffic. Takes the database session via the normal
    `get_db` dependency so it exercises the same connection path as real
    requests (and so tests can override it).
    """
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        logger.exception("Health check failed: database unreachable")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unavailable",
                "database": "unreachable",
                "detail": type(exc).__name__,
            },
        )
    return JSONResponse(status_code=200, content={"status": "ok", "database": "ok"})
