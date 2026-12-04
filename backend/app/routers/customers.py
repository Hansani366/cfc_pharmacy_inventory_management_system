"""Customer profiles & consents (Phase 2).

Customers are keyed by phone number (the WhatsApp number or the caller ID that the chat or voice agent
sees). Profiles are created/updated implicitly whenever the agent submits a
prescription or an order — `upsert_customer` below is the single write path —
and admins can browse them and adjust consents in the SPA.

PDPA posture: we store only what fulfilment needs (phone, name, consents,
preferred branch). Consents default to False and are only set True by an
explicit customer action relayed through the agent.
"""

import re
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..database import get_db
from ..deps import require_admin
from ..models import doc_out, docs_out
from ..schemas import CustomerConsentUpdate

router = APIRouter()


async def upsert_customer(
    db: AsyncIOMotorDatabase,
    phone: str,
    name: str = "",
    consents: dict | None = None,
) -> None:
    """Create/update the profile for a phone number. Only fills missing name;
    consent flags are OR-ed in (an explicit grant is never silently revoked
    here — revocation goes through the consent endpoint)."""
    now = datetime.now(UTC)
    update: dict = {
        "$setOnInsert": {
            "phone": phone,
            "consents": {"prescription_storage": False, "reminders": False, "marketing": False},
            "created_at": now,
        },
        "$set": {"last_seen_at": now},
    }
    if name:
        update["$set"]["name"] = name
    await db.customers.update_one({"phone": phone}, update, upsert=True)
    if consents:
        granted = {f"consents.{k}": True for k, v in consents.items() if v}
        if granted:
            await db.customers.update_one({"phone": phone}, {"$set": granted})


@router.get("")
async def list_customers(
    q: str | None = Query(default=None, description="Phone or name fragment"),
    limit: int = Query(default=100, ge=1, le=500),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> list[dict]:
    filt: dict = {}
    if q and q.strip():
        # Escape the text. A phone number starts with "+", which is a regex symbol.
        safe = re.escape(q.strip())
        filt = {"$or": [
            {"phone": {"$regex": safe, "$options": "i"}},
            {"name": {"$regex": safe, "$options": "i"}},
        ]}
    rows = [c async for c in db.customers.find(filt).sort("last_seen_at", -1).limit(limit)]
    return docs_out(rows)


@router.patch("/{phone}/consents")
async def update_consents(
    phone: str,
    body: CustomerConsentUpdate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> dict:
    update = {f"consents.{k}": v for k, v in body.model_dump().items() if v is not None}
    if not update:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No consent fields to update")
    res = await db.customers.update_one({"phone": phone}, {"$set": update})
    if not res.matched_count:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")
    return doc_out(await db.customers.find_one({"phone": phone})) or {}
