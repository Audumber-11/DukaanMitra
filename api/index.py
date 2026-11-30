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

# A brand-new serverless instance starts with an empty schema. Load the demo shop
# once so a fresh deployment always shows a working, populated app.
from sqlmodel import Session  # noqa: E402

from app.database import engine  # noqa: E402
from app.services.demo import demo_present, seed_demo_data  # noqa: E402

if os.getenv("DUKAANMITRA_SEED_DEMO", "1") == "1":
    try:
        with Session(engine) as _session:
            if not demo_present(_session):
                seed_demo_data(_session)
    except Exception as _exc:  # pragma: no cover - seeding must never break the API
        print(f"demo seeding skipped: {_exc}")

__all__ = ["app"]
