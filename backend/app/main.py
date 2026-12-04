from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import health, image, page, prefs, privacy, screen, sessions, ws
from app.config import get_settings
from app.db.session import init_db
from app.errors import register_exception_handlers
from app.logging_setup import configure_logging, get_logger
from app.observability.tracing import setup_tracing
from app.runtime import load_models

configure_logging()
log = get_logger("api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    init_db()
    settings.audio_dir.mkdir(parents=True, exist_ok=True)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    if settings.load_models_on_startup:
        load_models()
    log.info("api_started", runtime=settings.runtime_mode, role=settings.service_role)
    yield


app = FastAPI(
    title="AI Accessibility Narrator",
    description="Local-first audio narration for images, pages, and documents.",
    version="1.0.0",
    lifespan=lifespan,
)

register_exception_handlers(app)
setup_tracing(app)

_LOCAL_UI_ORIGINS = [
    f"http://{host}:{port}"
    for host in ("localhost", "127.0.0.1")
    for port in range(3000, 3011)
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_LOCAL_UI_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(image.router)
app.include_router(page.router)
app.include_router(sessions.router)
app.include_router(privacy.router)
app.include_router(prefs.router)
app.include_router(screen.router)
app.include_router(ws.router)

settings = get_settings()
settings.audio_dir.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=str(settings.audio_dir)), name="media")
