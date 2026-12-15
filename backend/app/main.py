"""FastAPI entry point. Run: uvicorn app.main:app --reload"""
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .db import SessionLocal, init_db
from .routers import applications, jobs, resumes, system
from .services import sync_index

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal() as db:
        added = sync_index(db)
        if added:
            logging.getLogger("startup").info("Rebuilt search index for %d jobs", added)
    yield


settings = get_settings()
app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan,
              description="Match your resume to jobs, see missing skills, and draft tailored applications with an AI agent.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

for r in (system.router, resumes.router, jobs.router, applications.router):
    app.include_router(r)

# Serve the built React app from the same server when it exists (used by the single Docker image).
_static = os.environ.get("FRONTEND_DIST", os.path.join(os.path.dirname(__file__), "..", "static"))
if os.path.isdir(_static):
    app.mount("/assets", StaticFiles(directory=os.path.join(_static, "assets")), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            from fastapi import HTTPException
            raise HTTPException(404, "Not found")
        root = os.path.realpath(_static)
        file = os.path.realpath(os.path.join(root, path))
        if path and file.startswith(root + os.sep) and os.path.isfile(file):
            return FileResponse(file)
        return FileResponse(os.path.join(_static, "index.html"))
