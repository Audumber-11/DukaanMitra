"""Voice assistant endpoints."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, col, select

from ..database import get_session
from ..models import Customer, Product, VoiceCommandLog
from ..schemas import VoiceCommandRequest
from ..services.ledger import balances_by_customer
from ..voice.replies import examples_for
from ..voice.service import handle_voice_command

router = APIRouter(prefix="/api/voice", tags=["voice"])


@router.post("/command")
def run_command(
    payload: VoiceCommandRequest, session: Session = Depends(get_session)
) -> dict:
    return handle_voice_command(
        session, payload.transcript, payload.language, payload.confirm
    )


@router.get("/examples")
def examples(
    language: Literal["mr", "hi", "en"] = "mr", session: Session = Depends(get_session)
) -> dict:
    balances = balances_by_customer(session)
    customers = sorted(
        (
            {"name": row.name, "balance_paise": balances.get(row.id, 0)}
            for row in session.exec(select(Customer)).all()
        ),
        key=lambda row: row["balance_paise"],
        reverse=True,
    )
    products = [
        {"name": row.name, "selling_price_paise": row.selling_price_paise}
        for row in session.exec(select(Product)).all()
    ]
    return {
        "language": language,
        "examples": examples_for(language, customers, products),
    }


@router.get("/history")
def history(
    limit: int = Query(default=12, ge=1, le=50), session: Session = Depends(get_session)
) -> dict:
    rows = session.exec(
        select(VoiceCommandLog).order_by(col(VoiceCommandLog.created_at).desc()).limit(limit)
    ).all()
    return {
        "items": [
            {
                "id": row.id,
                "transcript": row.transcript,
                "language": row.language,
                "intent": row.intent,
                "status": row.status,
                "understood": row.understood,
                "response_text": row.response_text,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }
