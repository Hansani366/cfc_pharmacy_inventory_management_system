"""Prescription intake & pharmacist review workflow (Phase 2).

Flow:  chat agent POSTs the customer's prescription photo (consent required)
       → status "received" in the branch pharmacist's queue
       → pharmacist opens it in the console: "start_review" → "in_review"
       → pharmacist builds a priced quote → "quoted"
       → customer accepts in chat (agent relays via /confirm) → "approved"
         + an `rx` order is created, traceable to the quoting pharmacist
       → or the customer declines / pharmacist rejects → "cancelled"/"rejected"

The bot NEVER validates or interprets the prescription — every quote and
approval is recorded against a named pharmacist account (compliance gate).

Images are encrypted at rest (Fernet) in `prescription_images` and purged
automatically after `prescription_retention_days` via a TTL index; the
prescription record itself is retained as the audit trail.
"""

import base64
import logging
from datetime import datetime, timedelta, timezone

from bson.binary import Binary
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..config import settings
from ..crypto import decrypt_bytes, encrypt_bytes
from ..database import get_db
from ..deps import get_current_user, require_admin, scope_branch
from ..models import doc_out, docs_out, next_reference, to_object_id
from ..schemas import PrescriptionActionIn, PrescriptionAgentIn, PrescriptionConfirmIn
from .agent import _resolve_branches
from .customers import upsert_customer
from .orders import create_order_record

log = logging.getLogger("uvicorn.error")

router = APIRouter()

MAX_IMAGE_BYTES = 8 * 1024 * 1024  # WhatsApp images are ~0.1–2 MB


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_prescription(
    body: PrescriptionAgentIn,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(require_admin),  # the chat agent's service account
) -> dict:
    if not body.consent:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Customer consent is required before storing a prescription image",
        )

    branch_oids, branch_docs = await _resolve_branches(db, body.branch)
    if not branch_oids:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No branch matched that name")
    if len(branch_oids) > 1:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Branch name is ambiguous: " + "; ".join(b.get("name", "?") for b in branch_docs[:5]),
        )
    branch = branch_docs[0]

    try:
        raw = base64.b64decode(body.image_base64, validate=True)
    except Exception:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "image_base64 is not valid base64")
    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Image too large (max 8 MB)")

    now = datetime.now(timezone.utc)
    reference = await next_reference(db, "prescriptions", "RX")
    doc = {
        "reference": reference,
        "customer_phone": body.customer_phone.strip(),
        "customer_name": body.customer_name.strip(),
        "conversation_id": body.conversation_id,
        "branch_id": branch["_id"],
        "branch_name": branch.get("name"),
        "fulfilment": "pickup",
        "status": "received",
        "notes": body.notes,
        "quote": None,
        "reviewed_by": None,
        "rejected_reason": "",
        "order_id": None,
        "order_reference": None,
        "consent": {"prescription_storage": True, "consented_at": now},
        "created_at": now,
        "updated_at": now,
        "history": [{"status": "received", "by": user["_id"], "by_name": user.get("full_name"), "at": now}],
    }
    res = await db.prescriptions.insert_one(doc)
    await db.prescription_images.insert_one({
        "prescription_id": res.inserted_id,
        "data": Binary(encrypt_bytes(raw)),
        "mime": body.image_mime or "image/jpeg",
        "size": len(raw),
        "created_at": now,
        "purge_at": now + timedelta(days=settings.prescription_retention_days),
    })
    await upsert_customer(
        db, body.customer_phone.strip(), body.customer_name.strip(),
        consents={"prescription_storage": True},
    )
    return doc_out(await db.prescriptions.find_one({"_id": res.inserted_id})) or {}


@router.get("")
async def list_prescriptions(
    status_filter: str | None = Query(default=None, alias="status"),
    branch_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> list[dict]:
    effective = scope_branch(branch_id, user)
    filt: dict = {}
    if effective:
        filt["branch_id"] = to_object_id(effective)
    if status_filter:
        filt["status"] = status_filter
    rows = [p async for p in db.prescriptions.find(filt).sort("created_at", -1).limit(limit)]
    return docs_out(rows)


@router.get("/{prescription_id}/image")
async def get_prescription_image(
    prescription_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    oid = to_object_id(prescription_id)
    if not oid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prescription not found")
    doc = await db.prescriptions.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prescription not found")
    scope_branch(str(doc["branch_id"]), user)  # pharmacists: own branch only

    img = await db.prescription_images.find_one({"prescription_id": oid})
    if not img:
        raise HTTPException(
            status.HTTP_410_GONE,
            f"Image purged (retention: {settings.prescription_retention_days} days)",
        )
    try:
        raw = decrypt_bytes(bytes(img["data"]))
    except Exception:
        raise HTTPException(
            status.HTTP_410_GONE,
            "Image cannot be decrypted (encryption key changed since upload)",
        )
    return Response(content=raw, media_type=img.get("mime") or "image/jpeg")


@router.patch("/{prescription_id}")
async def prescription_action(
    prescription_id: str,
    body: PrescriptionActionIn,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> dict:
    oid = to_object_id(prescription_id)
    if not oid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prescription not found")
    doc = await db.prescriptions.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prescription not found")
    scope_branch(str(doc["branch_id"]), user)

    now = datetime.now(timezone.utc)
    current = doc["status"]
    update: dict = {"updated_at": now}

    if body.action == "start_review":
        if current != "received":
            raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot start review from '{current}'")
        update["status"] = "in_review"
        update["reviewed_by"] = user["_id"]

    elif body.action == "quote":
        if current not in ("received", "in_review"):
            raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot quote from '{current}'")
        if not body.items:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "A quote needs at least one item")
        items = []
        for it in body.items:
            items.append({
                "medicine_id": to_object_id(it.medicine_id) if it.medicine_id else None,
                "name": it.name,
                "quantity": it.quantity,
                "unit_price": it.unit_price,
                "line_total": round(it.quantity * it.unit_price, 2),
            })
        update["status"] = "quoted"
        update["reviewed_by"] = user["_id"]
        update["quote"] = {
            "items": items,
            "total": round(sum(i["line_total"] for i in items), 2),
            "note": body.note,
            "quoted_by": user["_id"],
            "quoted_by_name": user.get("full_name"),
            "quoted_at": now,
        }

    else:  # reject
        if current in ("approved", "rejected", "cancelled"):
            raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot reject from '{current}'")
        if not body.reason.strip():
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "A rejection needs a reason")
        update["status"] = "rejected"
        update["reviewed_by"] = user["_id"]
        update["rejected_reason"] = body.reason.strip()

    await db.prescriptions.update_one(
        {"_id": oid},
        {
            "$set": update,
            "$push": {"history": {
                "status": update["status"], "by": user["_id"],
                "by_name": user.get("full_name"), "at": now, "note": body.note or body.reason,
            }},
        },
    )
    return doc_out(await db.prescriptions.find_one({"_id": oid})) or {}


@router.post("/{reference}/confirm")
async def confirm_quote(
    reference: str,
    body: PrescriptionConfirmIn,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(require_admin),  # the chat agent's service account
) -> dict:
    """Customer's accept/decline of a quote, relayed by the chat agent. On
    accept, creates the `rx` order traceable to the quoting pharmacist."""
    doc = await db.prescriptions.find_one({"reference": reference.strip().upper()})
    if not doc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prescription not found")
    if doc.get("customer_phone") != body.customer_phone.strip():
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "This prescription belongs to a different phone number",
        )
    if doc["status"] != "quoted":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Prescription is '{doc['status']}', not awaiting confirmation",
        )

    now = datetime.now(timezone.utc)
    if not body.accept:
        await db.prescriptions.update_one(
            {"_id": doc["_id"]},
            {
                "$set": {"status": "cancelled", "updated_at": now},
                "$push": {"history": {"status": "cancelled", "by": user["_id"],
                                      "by_name": "Customer (via chat)", "at": now}},
            },
        )
        return {"reference": doc["reference"], "status": "cancelled", "order": None}

    quote = doc.get("quote") or {}
    order = await create_order_record(
        db,
        order_type="rx",
        customer_phone=doc["customer_phone"],
        customer_name=doc.get("customer_name", ""),
        branch_id=doc["branch_id"],
        branch_name=doc.get("branch_name", ""),
        items=[{
            "medicine_id": i.get("medicine_id"),
            "name": i["name"],
            "quantity": i["quantity"],
            "unit": "",
            "unit_price": i["unit_price"],
            "line_total": i["line_total"],
            "is_otc": False,
        } for i in quote.get("items", [])],
        conversation_id=doc.get("conversation_id", ""),
        actor=user,
        prescription_id=doc["_id"],
        prescription_reference=doc["reference"],
        approved_by=quote.get("quoted_by"),
        approved_by_name=quote.get("quoted_by_name"),
    )
    await db.prescriptions.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "status": "approved",
                "order_id": to_object_id(order["id"]),
                "order_reference": order["reference"],
                "updated_at": now,
            },
            "$push": {"history": {"status": "approved", "by": user["_id"],
                                  "by_name": "Customer accepted quote (via chat)", "at": now}},
        },
    )
    return {"reference": doc["reference"], "status": "approved", "order": order}
