import re
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..database import get_db
from ..deps import get_current_user, scope_branch
from ..models import doc_out, docs_out, to_object_id
from ..schemas import StockInRequest, StockOutRequest

router = APIRouter()


def _today_iso() -> str:
    return datetime.now(UTC).date().isoformat()


@router.get("")
async def list_stock(
    branch_id: str | None = Query(default=None),
    q: str | None = Query(default=None),
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> list[dict]:
    effective = scope_branch(branch_id, user)
    filt: dict = {}
    if effective:
        filt["branch_id"] = to_object_id(effective)

    if q and q.strip():
        # match medicine name via lookup-then-filter.
        # Escape the text so "(" or "+" is a normal letter and not a regex symbol.
        safe = re.escape(q.strip())
        med_ids = [
            d["_id"] async for d in db.medicines.find(
                {"$or": [
                    {"name": {"$regex": safe, "$options": "i"}},
                    {"sku": {"$regex": safe, "$options": "i"}},
                    {"generic_name": {"$regex": safe, "$options": "i"}},
                ]},
                {"_id": 1},
            )
        ]
        filt["medicine_id"] = {"$in": med_ids}

    rows = [d async for d in db.stocks.find(filt).sort("expiry_date", 1)]
    return await _enrich(db, rows)


@router.post("/in", status_code=status.HTTP_201_CREATED)
async def stock_in(
    body: StockInRequest,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> dict:
    branch_id = scope_branch(body.branch_id, user)
    med_oid = to_object_id(body.medicine_id)
    branch_oid = to_object_id(branch_id) if branch_id else None
    if not med_oid or not branch_oid:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid medicine or branch")
    if not await db.medicines.find_one({"_id": med_oid}):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Medicine not found")
    if not await db.branches.find_one({"_id": branch_oid}):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Branch not found")

    supplier_oid = to_object_id(body.supplier_id) if body.supplier_id else None
    now = datetime.now(UTC)
    key = {"medicine_id": med_oid, "branch_id": branch_oid, "batch_no": body.batch_no}

    await db.stocks.update_one(
        key,
        {
            "$inc": {"quantity": body.quantity},
            "$set": {
                "expiry_date": body.expiry_date.isoformat(),
                "cost_price": body.cost_price,
                "supplier_id": supplier_oid,
                "received_at": now,
            },
        },
        upsert=True,
    )

    await db.transactions.insert_one({
        "type": "in",
        "medicine_id": med_oid,
        "branch_id": branch_oid,
        "batch_no": body.batch_no,
        "quantity": body.quantity,
        "user_id": user["_id"],
        "related_branch_id": None,
        "note": body.note,
        "created_at": now,
    })

    return doc_out(await db.stocks.find_one(key)) or {}


@router.post("/out", status_code=status.HTTP_201_CREATED)
async def stock_out(
    body: StockOutRequest,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> dict:
    branch_id = scope_branch(body.branch_id, user)
    med_oid = to_object_id(body.medicine_id)
    branch_oid = to_object_id(branch_id) if branch_id else None
    if not med_oid or not branch_oid:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid medicine or branch")

    key = {"medicine_id": med_oid, "branch_id": branch_oid, "batch_no": body.batch_no}
    res = await db.stocks.find_one_and_update(
        {**key, "quantity": {"$gte": body.quantity}},
        {"$inc": {"quantity": -body.quantity}},
        return_document=True,
    )
    if not res:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Insufficient stock for this batch")

    await db.transactions.insert_one({
        "type": "out",
        "medicine_id": med_oid,
        "branch_id": branch_oid,
        "batch_no": body.batch_no,
        "quantity": body.quantity,
        "user_id": user["_id"],
        "related_branch_id": None,
        "note": body.note,
        "created_at": datetime.now(UTC),
    })

    return doc_out(res) or {}


@router.get("/expiring")
async def expiring_soon(
    days: int = Query(default=30, ge=1, le=365),
    branch_id: str | None = Query(default=None),
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> list[dict]:
    effective = scope_branch(branch_id, user)
    cutoff = (datetime.now(UTC) + timedelta(days=days)).date().isoformat()
    filt: dict = {
        "quantity": {"$gt": 0},
        "expiry_date": {"$lte": cutoff},
    }
    if effective:
        filt["branch_id"] = to_object_id(effective)
    rows = [d async for d in db.stocks.find(filt).sort("expiry_date", 1)]
    return await _enrich(db, rows)


@router.get("/low")
async def low_stock(
    branch_id: str | None = Query(default=None),
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> list[dict]:
    effective = scope_branch(branch_id, user)
    # Aggregate quantity per (medicine, branch), then compare to medicine.reorder_level
    match: dict = {}
    if effective:
        match["branch_id"] = to_object_id(effective)

    pipeline: list[dict] = []
    if match:
        pipeline.append({"$match": match})
    pipeline += [
        {"$group": {
            "_id": {"medicine_id": "$medicine_id", "branch_id": "$branch_id"},
            "quantity": {"$sum": "$quantity"},
        }},
        {"$lookup": {
            "from": "medicines",
            "localField": "_id.medicine_id",
            "foreignField": "_id",
            "as": "medicine",
        }},
        {"$unwind": "$medicine"},
        {"$match": {"$expr": {"$lte": ["$quantity", "$medicine.reorder_level"]}}},
        {"$lookup": {
            "from": "branches",
            "localField": "_id.branch_id",
            "foreignField": "_id",
            "as": "branch",
        }},
        {"$unwind": "$branch"},
        {"$project": {
            "_id": 0,
            "medicine_id": "$_id.medicine_id",
            "branch_id": "$_id.branch_id",
            "medicine_name": "$medicine.name",
            "medicine_sku": "$medicine.sku",
            "unit": "$medicine.unit",
            "reorder_level": "$medicine.reorder_level",
            "branch_name": "$branch.name",
            "quantity": 1,
        }},
        {"$sort": {"quantity": 1}},
    ]

    rows = [d async for d in db.stocks.aggregate(pipeline)]
    return docs_out(rows)


async def _enrich(db: AsyncIOMotorDatabase, rows: list[dict]) -> list[dict]:
    """Attach medicine/branch/supplier names so the UI doesn't need extra lookups."""
    if not rows:
        return []
    med_ids = {r["medicine_id"] for r in rows if r.get("medicine_id")}
    branch_ids = {r["branch_id"] for r in rows if r.get("branch_id")}
    sup_ids = {r["supplier_id"] for r in rows if r.get("supplier_id")}

    meds = {m["_id"]: m async for m in db.medicines.find({"_id": {"$in": list(med_ids)}})}
    branches = {b["_id"]: b async for b in db.branches.find({"_id": {"$in": list(branch_ids)}})}
    sups = {s["_id"]: s async for s in db.suppliers.find({"_id": {"$in": list(sup_ids)}})}

    out: list[dict] = []
    for r in rows:
        d = doc_out(r) or {}
        med = meds.get(r.get("medicine_id"))
        if med:
            d["medicine_name"] = med.get("name")
            d["medicine_sku"] = med.get("sku")
            d["unit"] = med.get("unit")
            d["reorder_level"] = med.get("reorder_level")
        br = branches.get(r.get("branch_id"))
        if br:
            d["branch_name"] = br.get("name")
        sup = sups.get(r.get("supplier_id"))
        if sup:
            d["supplier_name"] = sup.get("name")
        out.append(d)
    return out
