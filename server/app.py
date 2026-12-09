"""Saqi's small server: a health check and the built site as plain files.

Serves dist/site/ when it exists (made by scripts/build.py), else web/.
Holds no database and reads no request logs.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[1]


def site_dir() -> Path:
    built = ROOT / "dist" / "site"
    return built if built.is_dir() else ROOT / "web"


app = FastAPI(title="Saqi", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


app.mount("/", StaticFiles(directory=site_dir(), html=True), name="site")
