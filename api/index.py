"""Vercel entrypoint: exposes the FastAPI app as a single serverless function.

Vercel's Python runtime does not support multi-segment catch-all routes, so
vercel.json forwards every /api/* request here and passes the original tail in
a ``__path`` query parameter. The wrapper below turns that back into the real
request path before FastAPI routes the call.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlencode

# Vercel's filesystem is read-only apart from /tmp, so point SQLite there
# unless a real DATABASE_URL (for example Postgres) is configured.
if not os.getenv("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "sqlite:////tmp/dukaanmitra.db"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.main import app as fastapi_app  # noqa: E402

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


class _RestorePath:
    """ASGI middleware that undoes the /api/* rewrite."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope.get("type") == "http":
            query = parse_qs(scope.get("query_string", b"").decode(), keep_blank_values=True)
            tail = query.pop("__path", None)
            if tail:
                scope = dict(scope)
                scope["path"] = "/api/" + tail[0].lstrip("/")
                scope["raw_path"] = scope["path"].encode()
                scope["query_string"] = urlencode(query, doseq=True).encode()
        await self.inner(scope, receive, send)


app = _RestorePath(fastapi_app)

__all__ = ["app"]
