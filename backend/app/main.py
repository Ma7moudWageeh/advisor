"""AdVisor Backend — Main FastAPI Application Entrypoint.

Configures lifespan initialization (database schema & ML artifact caching),
CORS, request tracing, router mounting, and uniform error handlers.
Reference: docs/04_system_architecture_and_specs.md §1, §3.1.
"""

from contextlib import asynccontextmanager
import time
from typing import AsyncGenerator
import uuid

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.v1.blueprint import router as blueprint_router
from backend.app.api.v1.calendar import router as calendar_router
from backend.app.api.v1.content_plan import router as content_plan_router
from backend.app.api.v1.feedback import router as feedback_router
from backend.app.api.v1.health import router as health_router
from backend.app.api.v1.llm import router as llm_router
from backend.app.api.v1.scheduler import router as scheduler_router
from backend.app.api.v1.strategy import router as strategy_router
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.db.session import Base, engine
from ml_engine.inference.predictor import StrategyPredictor


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Lifespan handler: creates database tables and pre-warms ML artifacts bundle."""
    logger.info("Initializing database schema...")
    Base.metadata.create_all(bind=engine)

    logger.info("Pre-warming ML model artifacts bundle...")
    StrategyPredictor.get_bundle()
    logger.info("ML model artifacts loaded successfully. Application ready.")

    yield

    logger.info("AdVisor backend shutting down.")


def create_app() -> FastAPI:
    """FastAPI application factory."""
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        openapi_url=f"{settings.API_PREFIX}/openapi.json",
        docs_url=f"{settings.API_PREFIX}/docs",
        redoc_url=f"{settings.API_PREFIX}/redoc",
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Request ID and Latency Tracing Middleware
    @app.middleware("http")
    async def trace_and_timing_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        start_time = time.perf_counter()

        response: Response = await call_next(request)

        duration_ms = (time.perf_counter() - start_time) * 1000.0
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Process-Time-Ms"] = f"{duration_ms:.2f}"
        return response

    # Uniform Error Handlers
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Input validation failed for request payload.",
                    "details": exc.errors(),
                }
            },
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": f"HTTP_{exc.status_code}",
                    "message": str(exc.detail),
                }
            },
        )

    # Mount API v1 routers
    app.include_router(health_router, prefix=settings.API_PREFIX)
    app.include_router(llm_router, prefix=settings.API_PREFIX)
    app.include_router(strategy_router, prefix=settings.API_PREFIX)
    app.include_router(content_plan_router, prefix=settings.API_PREFIX)
    app.include_router(calendar_router, prefix=settings.API_PREFIX)
    app.include_router(blueprint_router, prefix=settings.API_PREFIX)
    app.include_router(scheduler_router, prefix=settings.API_PREFIX)
    app.include_router(feedback_router, prefix=settings.API_PREFIX)

    return app


app = create_app()
