from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..database import get_db
from ..deps import get_current_user, scope_branch
from ..models import to_object_id

router = APIRouter()


@router.get("")
async def dashboard(
    branch_id: str | None = Query(default=None),
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> dict:
    effective = scope_branch(branch_id, user)
    branch_oid = to_object_id(effective) if effective else None

    stock_match: dict = {"quantity": {"$gt": 0}}
    if branch_oid:
        stock_match["branch_id"] = branch_oid

    total_medicines = await db.medicines.count_documents({})
    total_branches = await db.branches.count_documents({})
    total_suppliers = await db.suppliers.count_documents({})

    # Aggregate per-branch quantity for low-stock detection
    low_pipeline: list[dict] = []
    if branch_oid:
        low_pipeline.append({"$match": {"branch_id": branch_oid}})
    low_pipeline += [
        {"$group": {
            "_id": {"m": "$medicine_id", "b": "$branch_id"},
            "qty": {"$sum": "$quantity"},
        }},
        {"$lookup": {
            "from": "medicines",
            "localField": "_id.m",
            "foreignField": "_id",
            "as": "med",
        }},
        {"$unwind": "$med"},
        {"$match": {"$expr": {"$lte": ["$qty", "$med.reorder_level"]}}},
        {"$count": "n"},
    ]
    low_doc = [d async for d in db.stocks.aggregate(low_pipeline)]
    low_count = low_doc[0]["n"] if low_doc else 0

    # Expiring within 30 days
    cutoff = (datetime.now(timezone.utc) + timedelta(days=30)).date().isoformat()
    expiring_match = {**stock_match, "expiry_date": {"$lte": cutoff}}
    expiring_count = await db.stocks.count_documents(expiring_match)

    # Stock value = sum(quantity * cost_price)
    value_pipeline: list[dict] = [{"$match": stock_match}, {
        "$group": {
            "_id": None,
            "value": {"$sum": {"$multiply": ["$quantity", {"$ifNull": ["$cost_price", 0]}]}},
            "units": {"$sum": "$quantity"},
        }
    }]
    val_doc = [d async for d in db.stocks.aggregate(value_pipeline)]
    stock_value = float(val_doc[0]["value"]) if val_doc else 0.0
    total_units = int(val_doc[0]["units"]) if val_doc else 0

    # Recent transactions
    tx_filt: dict = {}
    if branch_oid:
        tx_filt["branch_id"] = branch_oid
    recent_rows = [d async for d in db.transactions.find(tx_filt).sort("created_at", -1).limit(10)]

    med_ids = {r["medicine_id"] for r in recent_rows if r.get("medicine_id")}
    meds = {m["_id"]: m async for m in db.medicines.find({"_id": {"$in": list(med_ids)}})}
    br_ids = {r.get("branch_id") for r in recent_rows} | {r.get("related_branch_id") for r in recent_rows}
    br_ids = {b for b in br_ids if b is not None}
    branches = {b["_id"]: b async for b in db.branches.find({"_id": {"$in": list(br_ids)}})}

    recent = []
    for r in recent_rows:
        recent.append({
            "id": str(r["_id"]),
            "type": r.get("type"),
            "quantity": r.get("quantity"),
            "batch_no": r.get("batch_no"),
            "note": r.get("note", ""),
            "created_at": r.get("created_at").isoformat() if r.get("created_at") else None,
            "medicine_name": (meds.get(r.get("medicine_id")) or {}).get("name"),
            "branch_name": (branches.get(r.get("branch_id")) or {}).get("name"),
            "related_branch_name": (branches.get(r.get("related_branch_id")) or {}).get("name"),
        })

    return {
        "scope_branch_id": str(branch_oid) if branch_oid else None,
        "totals": {
            "medicines": total_medicines,
            "branches": total_branches,
            "suppliers": total_suppliers,
            "low_stock": low_count,
            "expiring_soon": expiring_count,
            "stock_value": round(stock_value, 2),
            "total_units": total_units,
        },
        "recent_transactions": recent,
    }
