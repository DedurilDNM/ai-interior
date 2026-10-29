from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import engine, Base
from app.api.v1.api import api_router

from app.models import project, uploaded_plan, parsed_plan, processing_job  # noqa
from app.models import layout_variant  # noqa
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    docs_url="/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.on_event("startup")
async def startup_event():
    # задачи парсинга, оборванные прошлым перезапуском, иначе висели бы
    # в running навсегда, а фронт ждал бы их
    from app.services.parsing_service import parsing_service
    n = parsing_service.fail_interrupted_jobs()
    if n:
        logging.getLogger(__name__).warning(f"Marked {n} interrupted parsing job(s) as failed")
    logging.getLogger(__name__).info(f"SERVER STARTED: {settings.PROJECT_NAME} v{settings.VERSION}")
