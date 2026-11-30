"""Shop profile, demo data and reset endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..database import get_session
from ..models import CreditTransaction, Customer, Expense, Product, Sale, ShopProfile, VoiceCommandLog
from ..schemas import ShopSettingsUpdate
from ..services.demo import clear_demo_data, demo_present, reset_all_data, seed_demo_data

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _profile(session: Session) -> ShopProfile:
    profile = session.exec(select(ShopProfile).where(ShopProfile.id == 1)).first()
    if profile is None:
        profile = ShopProfile(id=1)
        session.add(profile)
        session.commit()
        session.refresh(profile)
    return profile


def _counts(session: Session) -> dict:
    return {
        "products": len(session.exec(select(Product)).all()),
        "customers": len(session.exec(select(Customer)).all()),
        "sales": len(session.exec(select(Sale)).all()),
        "expenses": len(session.exec(select(Expense)).all()),
        "credit_entries": len(session.exec(select(CreditTransaction)).all()),
        "voice_commands": len(session.exec(select(VoiceCommandLog)).all()),
    }


@router.get("")
def read_settings(session: Session = Depends(get_session)) -> dict:
    profile = _profile(session)
    counts = _counts(session)
    return {
        "shop_name": profile.shop_name,
        "owner_name": profile.owner_name,
        "language": profile.language,
        "currency": "INR",
        "demo_data_present": demo_present(session),
        "has_data": any(
            counts[key] for key in ("products", "customers", "sales", "expenses", "credit_entries")
        ),
        "counts": counts,
    }


@router.patch("")
def update_settings(
    payload: ShopSettingsUpdate, session: Session = Depends(get_session)
) -> dict:
    profile = _profile(session)
    updates = payload.model_dump(exclude_unset=True)
    for key, value in updates.items():
        if value is not None:
            setattr(profile, key, value)
    session.add(profile)
    session.commit()
    session.refresh(profile)
    return {
        "shop_name": profile.shop_name,
        "owner_name": profile.owner_name,
        "language": profile.language,
    }


@router.post("/demo-data")
def load_demo_data(session: Session = Depends(get_session)) -> dict:
    counts = seed_demo_data(session)
    return {
        "loaded": True,
        "counts": counts,
        "message": "Demo data loaded. All records are labelled demo data and can be removed.",
    }


@router.delete("/demo-data")
def remove_demo_data(session: Session = Depends(get_session)) -> dict:
    removed = clear_demo_data(session)
    return {"removed": True, **removed, "message": "Demo data removed"}


@router.post("/reset")
def reset_everything(session: Session = Depends(get_session)) -> dict:
    removed = reset_all_data(session)
    return {"reset": True, "removed": removed, "message": "All business data was deleted"}
