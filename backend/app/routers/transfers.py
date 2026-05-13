from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..database import get_db
from ..deps import get_current_user
from ..models import doc_out, docs_out, to_object_id
from ..schemas import TransferRequest

router = APIRouter()


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_transfer(
    body: TransferRequest,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> dict:
    if body.from_branch_id == body.to_branch_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Source and destination must differ")

    med_oid = to_object_id(body.medicine_id)
    from_oid = to_object_id(body.from_branch_id)
    to_oid = to_object_id(body.to_branch_id)
    if not (med_oid and from_oid and to_oid):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid id(s)")

    # Pharmacists may only transfer FROM their own branch.
    if user.get("role") == "pharmacist":
        own = user.get("branch_id")
        if not own or own != from_oid:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Can only transfer out of your branch")

    if not await db.branches.find_one({"_id": to_oid}):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Destination branch not found")

    source_key = {"medicine_id": med_oid, "branch_id": from_oid, "batch_no": body.batch_no}
    source = await db.stocks.find_one_and_update(
        {**source_key, "quantity": {"$gte": body.quantity}},
        {"$inc": {"quantity": -body.quantity}},
        return_document=True,
    )
    if not source:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Insufficient stock at source branch")

    dest_key = {"medicine_id": med_oid, "branch_id": to_oid, "batch_no": body.batch_no}
    await db.stocks.update_one(
        dest_key,
        {
            "$inc": {"quantity": body.quantity},
            "$setOnInsert": {
                "expiry_date": source.get("expiry_date"),
                "cost_price": source.get("cost_price", 0.0),
                "supplier_id": source.get("supplier_id"),
                "received_at": datetime.now(timezone.utc),
            },
        },
        upsert=True,
    )

    now = datetime.now(timezone.utc)
    await db.transactions.insert_many([
        {
            "type": "transfer_out", "medicine_id": med_oid, "branch_id": from_oid,
            "batch_no": body.batch_no, "quantity": body.quantity, "user_id": user["_id"],
            "related_branch_id": to_oid, "note": body.note, "created_at": now,
        },
        {
            "type": "transfer_in", "medicine_id": med_oid, "branch_id": to_oid,
            "batch_no": body.batch_no, "quantity": body.quantity, "user_id": user["_id"],
            "related_branch_id": from_oid, "note": body.note, "created_at": now,
        },
    ])

    return {"ok": True}


@router.get("")
async def list_transfers(
    branch_id: str | None = Query(default=None),
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> list[dict]:
    filt: dict = {"type": {"$in": ["transfer_in", "transfer_out"]}}
    if user.get("role") == "pharmacist":
        filt["branch_id"] = user["branch_id"]
    elif branch_id:
        oid = to_object_id(branch_id)
        if oid:
            filt["branch_id"] = oid

    rows = [d async for d in db.transactions.find(filt).sort("created_at", -1).limit(200)]
    return await _enrich(db, rows)


async def _enrich(db: AsyncIOMotorDatabase, rows: list[dict]) -> list[dict]:
    if not rows:
        return []
    med_ids = {r["medicine_id"] for r in rows if r.get("medicine_id")}
    branch_ids = {r.get("branch_id") for r in rows} | {r.get("related_branch_id") for r in rows}
    branch_ids = {b for b in branch_ids if b is not None}
    user_ids = {r.get("user_id") for r in rows if r.get("user_id")}

    meds = {m["_id"]: m async for m in db.medicines.find({"_id": {"$in": list(med_ids)}})}
    branches = {b["_id"]: b async for b in db.branches.find({"_id": {"$in": list(branch_ids)}})}
    users = {u["_id"]: u async for u in db.users.find({"_id": {"$in": list(user_ids)}})}

    out: list[dict] = []
    for r in rows:
        d = doc_out(r) or {}
        med = meds.get(r.get("medicine_id"))
        if med:
            d["medicine_name"] = med.get("name")
            d["medicine_sku"] = med.get("sku")
        br = branches.get(r.get("branch_id"))
        if br:
            d["branch_name"] = br.get("name")
        rb = branches.get(r.get("related_branch_id"))
        if rb:
            d["related_branch_name"] = rb.get("name")
        u = users.get(r.get("user_id"))
        if u:
            d["user_name"] = u.get("full_name")
        out.append(d)
    return out
