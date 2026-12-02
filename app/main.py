"""FastAPI application entry point for the Automated Inventory Reorder System."""

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.routers import api, pages

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(
    title="Automated Inventory Reorder System",
    description="Supermarket DBMS project powered by FastAPI, Jinja2, and SQLite.",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR / "static")), name="static")
app.include_router(api.router)
app.include_router(pages.router)
