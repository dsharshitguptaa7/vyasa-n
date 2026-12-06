import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.database import engine, SessionLocal, check_database_connection
from app.core.logging import logger
from app.services.seed_service import seed_all
from app.api.router import api_router
from app.schemas.response import ApiResponse, ApiErrorDetail


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan manager for startup and shutdown procedures.
    """
    logger.info("Initializing VYASA Core backend service...")
    
    # 1. Verify Database Connection
    if check_database_connection():
        logger.info("PostgreSQL database connection verified successfully.")
    else:
        logger.warning("Database connection could not be verified on startup.")

    # 2. Run Idempotent Seeding
    try:
        with SessionLocal() as db:
            seed_results = seed_all(db)
            logger.info("Database seeding completed: %s", seed_results)
    except Exception as exc:
        logger.error("Failed to execute database seeding: %s", str(exc))

    # 3. Validate Centralized Embedding Provider Configuration
    try:
        from app.modules.phd_rag.services.embedding_service import embedding_service
        provider_health = embedding_service.validate_provider(check_live=False)
        if provider_health["status"] == "HEALTHY":
            logger.info(
                "Embedding provider validated: model=%s, dimensions=%d, mode=%s",
                provider_health["model"],
                provider_health["dimensions"],
                provider_health["mode"],
            )
        else:
            logger.warning(
                "Embedding provider warning [%s]: %s",
                provider_health["status"],
                "; ".join(provider_health["issues"]),
            )
    except Exception as emb_exc:
        logger.warning("Embedding provider startup validation failed: %s", emb_exc)

    # 4. Start Periodic Scheduled Certificate Activation Worker
    import asyncio

    def _run_scheduled_activation():
        try:
            from app.modules.sama_veda.services.cms_service import SamaCmsService
            with SessionLocal() as db:
                SamaCmsService.activate_due_certificates(db)
        except Exception as e:
            logger.debug("Scheduled certificate activation background worker error: %s", e)

    async def _scheduled_activation_worker():
        while True:
            try:
                await asyncio.sleep(60)
                await asyncio.to_thread(_run_scheduled_activation)
            except asyncio.CancelledError:
                break

    activation_worker = asyncio.create_task(_scheduled_activation_worker())

    # 5. Start Periodic Weekly Scopus Synchronization Worker (ANVESHAN)
    def _run_due_scopus_sync():
        try:
            from app.workers.scopus_worker import ScopusWeeklySyncWorker

            ScopusWeeklySyncWorker().run_once()
        except Exception as e:
            logger.debug("Scheduled weekly Scopus sync worker error: %s", e)

    async def _weekly_scopus_worker():
        while True:
            try:
                await asyncio.sleep(max(60, int(settings.SCOPUS_SYNC_POLL_INTERVAL_SECONDS)))
                await asyncio.to_thread(_run_due_scopus_sync)
            except asyncio.CancelledError:
                break

    scopus_worker = (
        asyncio.create_task(_weekly_scopus_worker()) if settings.SCOPUS_SYNC_ENABLED else None
    )

    yield

    # Cancel background workers
    activation_worker.cancel()
    if scopus_worker is not None:
        scopus_worker.cancel()
    try:
        await activation_worker
    except asyncio.CancelledError:
        pass
    if scopus_worker is not None:
        try:
            await scopus_worker
        except asyncio.CancelledError:
            pass

    # Teardown database engine pool
    logger.info("Shutting down VYASA Core backend service...")
    engine.dispose()


app = FastAPI(
    title="VYASA Core Governance Backend",
    description="Foundational platform and identity service for the VYASA ecosystem",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_cors_headers(request: Request) -> dict:
    headers = {}
    origin = request.headers.get("origin")
    if origin:
        allowed = settings.cors_origins
        if origin in allowed or "*" in allowed:
            headers["Access-Control-Allow-Origin"] = origin
            headers["Access-Control-Allow-Credentials"] = "true"
            headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type, Accept, Origin, User-Agent"
    return headers


from app.modules.sama_veda.services.certificate_pdf_service import InstitutionalAssetResolutionError
from app.modules.sama_veda.phd.exceptions import PhdDomainError


@app.exception_handler(PhdDomainError)
async def phd_domain_exception_handler(req: Request, exc: PhdDomainError):
    return JSONResponse(
        status_code=exc.status_code,
        headers=_get_cors_headers(req),
        content=ApiResponse(
            success=False,
            message=exc.message,
            error=ApiErrorDetail(code=exc.code, details=exc.details),
        ).model_dump(),
    )


@app.exception_handler(InstitutionalAssetResolutionError)
async def institutional_asset_exception_handler(req: Request, exc: InstitutionalAssetResolutionError):
    logger.error(
        "Institutional branding asset unavailable during certificate generation: %s (Asset: %s)",
        str(exc),
        getattr(exc, "asset_name", "UNKNOWN"),
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        headers=_get_cors_headers(req),
        content=ApiResponse(
            success=False,
            message="Institutional certificate generation failed: Mandatory official university branding assets are temporarily unavailable. Please notify the system administrator.",
            error=ApiErrorDetail(code="INSTITUTIONAL_ASSET_UNAVAILABLE"),
        ).model_dump(),
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(req: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        headers=_get_cors_headers(req),
        content=ApiResponse(
            success=False,
            message=str(exc.detail),
            error=ApiErrorDetail(code=f"HTTP_{exc.status_code}"),
        ).model_dump(),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(req: Request, exc: RequestValidationError):
    serialized_errors = []
    error_summaries = []
    for err in exc.errors():
        item = dict(err)
        if "ctx" in item and isinstance(item["ctx"], dict):
            ctx = dict(item["ctx"])
            if "error" in ctx:
                ctx["error"] = str(ctx["error"])
            item["ctx"] = ctx
        serialized_errors.append(item)
        loc = ".".join(str(l) for l in item.get("loc", []) if l != "body")
        msg = item.get("msg", "Invalid value")
        error_summaries.append(f"{loc}: {msg}" if loc else msg)

    summary_message = f"Request validation failed: {'; '.join(error_summaries)}" if error_summaries else "Request validation failed"

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        headers=_get_cors_headers(req),
        content=ApiResponse(
            success=False,
            message=summary_message,
            error=ApiErrorDetail(code="VALIDATION_ERROR", details=serialized_errors),
        ).model_dump(),
    )


@app.exception_handler(Exception)
async def generic_exception_handler(req: Request, exc: Exception):
    logger.error("Unhandled exception: %s", str(exc), exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        headers=_get_cors_headers(req),
        content=ApiResponse(
            success=False,
            message="Internal server error",
            error=ApiErrorDetail(code="INTERNAL_SERVER_ERROR"),
        ).model_dump(),
    )


# Mount API Router
app.include_router(api_router, prefix=settings.API_PREFIX)


@app.get("/")
def root_status():
    return {
        "service": settings.SERVICE_NAME,
        "environment": settings.NODE_ENV,
        "status": "online",
        "docs": "/docs",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.PORT, reload=True)
