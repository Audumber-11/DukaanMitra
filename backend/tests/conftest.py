"""Pytest fixtures: isolated SQLite file per test session, clean data per test."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

TEST_DIR = Path(tempfile.mkdtemp(prefix="dukaanmitra-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(TEST_DIR / 'test.db').as_posix()}"

from sqlmodel import Session  # noqa: E402

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.demo import reset_all_data  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402


@pytest.fixture()
def client():
    with Session(engine) as session:
        reset_all_data(session)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def db_session():
    with Session(engine) as session:
        yield session


def make_product(client: TestClient, **overrides) -> dict:
    payload = {
        "name": "Rice",
        "category": "Grains",
        "purchase_price": 48,
        "selling_price": 62,
        "stock_qty": 25,
        "unit": "kg",
        "low_stock_threshold": 8,
    }
    payload.update(overrides)
    response = client.post("/api/products", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def make_customer(client: TestClient, name: str = "Ramesh", phone: str | None = None) -> dict:
    response = client.post("/api/customers", json={"name": name, "phone": phone})
    assert response.status_code == 201, response.text
    return response.json()


def voice(client: TestClient, transcript: str, language: str = "mr", confirm: bool = False) -> dict:
    response = client.post(
        "/api/voice/command",
        json={"transcript": transcript, "language": language, "confirm": confirm},
    )
    assert response.status_code == 200, response.text
    return response.json()
