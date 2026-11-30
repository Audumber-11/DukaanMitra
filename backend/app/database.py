"""SQLite engine, session handling, schema creation and money migration."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Iterator

from sqlalchemy import event
from sqlalchemy.engine import Connection, Engine
from sqlmodel import Session, SQLModel, create_engine, select

from .models import ShopProfile

logger = logging.getLogger("dukaanmitra.database")

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "dukaanmitra.db"


def _database_url() -> str:
    raw = os.getenv("DATABASE_URL", "").strip()
    if raw:
        return raw
    DEFAULT_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"


DATABASE_URL = _database_url()
IS_SQLITE = DATABASE_URL.startswith("sqlite")

engine = create_engine(
    DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False} if IS_SQLITE else {},
)


if IS_SQLITE:

    @event.listens_for(Engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _record):  # pragma: no cover - driver hook
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


# --------------------------------------------------------------------------- #
# One-time migration from rupee REAL columns to integer paise columns
# --------------------------------------------------------------------------- #

def _columns(conn: Connection, table: str) -> set[str]:
    return {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")}


def _add_column(conn: Connection, table: str, column: str, ddl: str) -> None:
    if column not in _columns(conn, table):
        conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def _drop_column(conn: Connection, table: str, column: str) -> None:
    if column in _columns(conn, table):
        conn.exec_driver_sql(f"ALTER TABLE {table} DROP COLUMN {column}")


def migrate_schema() -> None:
    """Upgrade a pre-existing rupee-based database in place.

    Fresh databases already have the new schema and skip every branch.  The
    migration is idempotent because each step checks PRAGMA table_info first.
    """
    if not IS_SQLITE:
        return
    with engine.begin() as conn:
        tables = {
            row[0]
            for row in conn.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

        if "products" in tables:
            _add_column(conn, "products", "purchase_price_paise", "INTEGER NOT NULL DEFAULT 0")
            _add_column(conn, "products", "selling_price_paise", "INTEGER NOT NULL DEFAULT 0")
            cols = _columns(conn, "products")
            if "purchase_price" in cols:
                conn.exec_driver_sql(
                    "UPDATE products SET purchase_price_paise = "
                    "CAST(ROUND(purchase_price * 100) AS INTEGER)"
                )
                _drop_column(conn, "products", "purchase_price")
            if "selling_price" in cols:
                conn.exec_driver_sql(
                    "UPDATE products SET selling_price_paise = "
                    "CAST(ROUND(selling_price * 100) AS INTEGER)"
                )
                _drop_column(conn, "products", "selling_price")

        if "sale_items" in tables:
            _add_column(conn, "sale_items", "unit_price_paise", "INTEGER NOT NULL DEFAULT 0")
            _add_column(conn, "sale_items", "unit_cost_paise", "INTEGER NOT NULL DEFAULT 0")
            _add_column(conn, "sale_items", "line_total_paise", "INTEGER NOT NULL DEFAULT 0")
            cols = _columns(conn, "sale_items")
            if "unit_price" in cols:
                conn.exec_driver_sql(
                    "UPDATE sale_items SET unit_price_paise = "
                    "CAST(ROUND(unit_price * 100) AS INTEGER)"
                )
                _drop_column(conn, "sale_items", "unit_price")
            if "unit_cost" in cols:
                conn.exec_driver_sql(
                    "UPDATE sale_items SET unit_cost_paise = "
                    "CAST(ROUND(unit_cost * 100) AS INTEGER)"
                )
                _drop_column(conn, "sale_items", "unit_cost")
            if "line_total" in cols:
                conn.exec_driver_sql(
                    "UPDATE sale_items SET line_total_paise = "
                    "CAST(ROUND(line_total * 100) AS INTEGER)"
                )
                _drop_column(conn, "sale_items", "line_total")

        if "sales" in tables:
            _add_column(conn, "sales", "subtotal_paise", "INTEGER NOT NULL DEFAULT 0")
            _add_column(conn, "sales", "amount_paid_paise", "INTEGER NOT NULL DEFAULT 0")
            _add_column(conn, "sales", "credit_paise", "INTEGER NOT NULL DEFAULT 0")
            _add_column(conn, "sales", "payment_status", "TEXT NOT NULL DEFAULT 'paid'")
            _add_column(conn, "sales", "payment_method", "TEXT NOT NULL DEFAULT 'cash'")
            _add_column(conn, "sales", "customer_id", "INTEGER REFERENCES customers(id)")
            _add_column(conn, "sales", "customer_name", "TEXT")
            cols = _columns(conn, "sales")
            if "total_amount" in cols:
                conn.exec_driver_sql(
                    "UPDATE sales SET subtotal_paise = "
                    "CAST(ROUND(total_amount * 100) AS INTEGER), "
                    "amount_paid_paise = CAST(ROUND(total_amount * 100) AS INTEGER), "
                    "credit_paise = 0, payment_status = 'paid', payment_method = 'cash'"
                )
                _drop_column(conn, "sales", "total_amount")
            if "sale_payments" in tables:
                conn.exec_driver_sql(
                    "INSERT INTO sale_payments (sale_id, method, amount_paise, created_at) "
                    "SELECT s.id, 'cash', s.amount_paid_paise, s.created_at FROM sales s "
                    "WHERE s.status = 'completed' AND s.amount_paid_paise > 0 "
                    "AND NOT EXISTS (SELECT 1 FROM sale_payments p WHERE p.sale_id = s.id)"
                )

        if "credit_transactions" in tables:
            _add_column(conn, "credit_transactions", "amount_paise", "INTEGER NOT NULL DEFAULT 0")
            _add_column(conn, "credit_transactions", "method", "TEXT")
            _add_column(conn, "credit_transactions", "sale_id", "INTEGER REFERENCES sales(id)")
            if "amount" in _columns(conn, "credit_transactions"):
                conn.exec_driver_sql(
                    "UPDATE credit_transactions SET amount_paise = "
                    "CAST(ROUND(amount * 100) AS INTEGER)"
                )
                _drop_column(conn, "credit_transactions", "amount")

        if "expenses" in tables:
            _add_column(conn, "expenses", "amount_paise", "INTEGER NOT NULL DEFAULT 0")
            if "amount" in _columns(conn, "expenses"):
                conn.exec_driver_sql(
                    "UPDATE expenses SET amount_paise = CAST(ROUND(amount * 100) AS INTEGER)"
                )
                _drop_column(conn, "expenses", "amount")

        if "stock_movements" in tables:
            _add_column(conn, "stock_movements", "unit_cost_paise", "INTEGER")
            _add_column(conn, "stock_movements", "total_cost_paise", "INTEGER")
            _add_column(conn, "stock_movements", "source", "TEXT NOT NULL DEFAULT 'manual'")

        if "voice_command_logs" in tables:
            _add_column(conn, "voice_command_logs", "auto_saved", "BOOLEAN NOT NULL DEFAULT 0")
            _add_column(conn, "voice_command_logs", "entity_type", "TEXT")
            _add_column(conn, "voice_command_logs", "entity_id", "INTEGER")

    logger.info("Schema check complete (paise migration applied if needed)")


def init_db() -> None:
    """Create missing tables, migrate old rupee columns, ensure shop profile."""
    SQLModel.metadata.create_all(engine)
    migrate_schema()
    with Session(engine) as session:
        profile = session.exec(select(ShopProfile).where(ShopProfile.id == 1)).first()
        if profile is None:
            session.add(ShopProfile(id=1))
            session.commit()


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
