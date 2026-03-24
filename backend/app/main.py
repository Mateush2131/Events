from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from app.database import Base, engine
from app.routers import auth, events, users

BACKEND_ROOT = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_ROOT.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"


def create_tables():
    Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    (BACKEND_ROOT / "data").mkdir(parents=True, exist_ok=True)
    create_tables()
    yield


app = FastAPI(
    title="Внутренние мероприятия",
    description="Учёт мероприятий и регистрация участников",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(events.router, prefix="/api")

if FRONTEND_DIR.is_dir():
    _app_js = FRONTEND_DIR / "js" / "app.js"

    @app.get("/app.js")
    def legacy_app_js():
        """Совместимость: запросы к /app.js (кэш, старые закладки) отдают тот же скрипт, что и /js/app.js."""
        if not _app_js.is_file():
            raise HTTPException(status_code=404, detail="Not found")
        return FileResponse(_app_js, media_type="application/javascript")

    @app.get("/favicon.ico")
    def favicon():
        return Response(status_code=204)

    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
