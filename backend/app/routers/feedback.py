"""Customer feedback / complaint tickets.

Phase 1 of the chat-agent roadmap: the chat AI agent captures structured
feedback (complaint / suggestion / quality issue) in conversation, POSTs it
here, and reads back a human-friendly reference (FB-00042) it can quote to
the customer. Admins triage the queue in the SPA.

Creation is open to any authenticated account (the agent service account
uses it); listing and status changes are admin-only.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ReturnDocument

from ..database import get_db
from ..deps import get_any_user, require_admin
from ..models import doc_out, docs_out, to_object_id
from ..schemas import FeedbackIn, FeedbackUpdate

router = APIRouter()


async def _next_reference(db: AsyncIOMotorDatabase) -> str:
    counter = await db.counters.find_one_and_update(
        {"_id": "feedback"},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return f"FB-{int(counter['seq']):05d}"


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_feedback(
    body: FeedbackIn,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_any_user),  # staff or an agent service account
) -> dict:
    reference = await _next_reference(db)
    doc = body.model_dump() | {
        "reference": reference,
        "status": "open",
        "resolution_note": "",
        "created_by": user["_id"],
        "created_at": datetime.now(UTC),
        "updated_at": None,
    }
    await db.feedback.insert_one(doc)
    created = await db.feedback.find_one({"reference": reference})
    return doc_out(created) or {}


@router.get("")
async def list_feedback(
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> list[dict]:
    filt: dict = {}
    if status_filter:
        filt["status"] = status_filter
    if category:
        filt["category"] = category
    cursor = db.feedback.find(filt).sort("created_at", -1).limit(limit)
    return docs_out([d async for d in cursor])


@router.patch("/{feedback_id}")
async def update_feedback(
    feedback_id: str,
    body: FeedbackUpdate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> dict:
    oid = to_object_id(feedback_id)
    if not oid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Feedback not found")
    update = {k: v for k, v in body.model_dump().items() if v is not None}
    if not update:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No fields to update")
    update["updated_at"] = datetime.now(UTC)
    res = await db.feedback.update_one({"_id": oid}, {"$set": update})
    if not res.matched_count:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Feedback not found")
    return doc_out(await db.feedback.find_one({"_id": oid})) or {}
