import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from campusgrow_api.deps import ApiError, close_pool
from campusgrow_api.routers.admin_crawler import router as admin_crawler_router
from campusgrow_api.routers.chat import router as chat_router
from campusgrow_api.services.crawler_ops import CrawlerWorker


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    worker: CrawlerWorker | None = None
    enabled = os.getenv("CRAWLER_WORKER_ENABLED", "true").strip().lower() in {"1", "true", "yes"}
    if enabled and "PYTEST_CURRENT_TEST" not in os.environ:
        worker = CrawlerWorker()
        worker.start()
    try:
        yield
    finally:
        if worker is not None:
            await worker.stop()
        close_pool()


app = FastAPI(title="CampusGrow-in API", lifespan=lifespan)


@app.exception_handler(ApiError)
async def api_error_handler(_request: object, exc: ApiError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


app.include_router(admin_crawler_router)
app.include_router(chat_router)


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "campusgrow-api"}
