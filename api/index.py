"""Vercel entrypoint: exposes the FastAPI app as a single serverless function.

All /api/* requests are rewritten here by vercel.json, so the browser keeps
using same-origin relative URLs exactly like it does behind the Vite proxy.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Vercel's filesystem is read-only apart from /tmp, so point SQLite there
# unless a real DATABASE_URL (for example Postgres) is configured.
if not os.getenv("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "sqlite:////tmp/dukaanmitra.db"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.main import app  # noqa: E402

__all__ = ["app"]
