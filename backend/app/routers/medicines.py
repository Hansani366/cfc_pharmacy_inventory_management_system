import re
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..database import get_db
from ..deps import get_current_user
from ..models import doc_out, docs_out, to_object_id
from ..schemas import MedicineIn, MedicineUpdate

router = APIRouter()


@router.get("")
async def list_medicines(
    q: str | None = Query(default=None),
    category_id: str | None = Query(default=None),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> list[dict]:
    filt: dict = {}
    if q and q.strip():
        # Escape the text so "(" or "+" is a normal letter and not a regex symbol
        safe = re.escape(q.strip())
        filt["$or"] = [
            {"name": {"$regex": safe, "$options": "i"}},
            {"generic_name": {"$regex": safe, "$options": "i"}},
            {"sku": {"$regex": safe, "$options": "i"}},
            {"manufacturer": {"$regex": safe, "$options": "i"}},
        ]
    if category_id:
        oid = to_object_id(category_id)
        if oid:
            filt["category_id"] = oid
    cursor = db.medicines.find(filt).sort("name", 1)
    return docs_out([d async for d in cursor])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_medicine(
    body: MedicineIn,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> dict:
    if await db.medicines.find_one({"sku": body.sku}):
        raise HTTPException(status.HTTP_409_CONFLICT, "SKU already exists")
    doc = body.model_dump()
    doc["category_id"] = to_object_id(body.category_id) if body.category_id else None
    doc["created_at"] = datetime.now(UTC)
    res = await db.medicines.insert_one(doc)
    return doc_out(await db.medicines.find_one({"_id": res.inserted_id})) or {}


@router.put("/{med_id}")
async def update_medicine(
    med_id: str,
    body: MedicineUpdate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> dict:
    oid = to_object_id(med_id)
    if not oid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Medicine not found")
    update: dict = {}
    payload = body.model_dump()
    for k, v in payload.items():
        if v is None:
            continue
        if k == "category_id":
            update[k] = to_object_id(v)
        else:
            update[k] = v
    if not update:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No fields to update")
    res = await db.medicines.update_one({"_id": oid}, {"$set": update})
    if not res.matched_count:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Medicine not found")
    return doc_out(await db.medicines.find_one({"_id": oid})) or {}


@router.delete("/{med_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_medicine(
    med_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> None:
    oid = to_object_id(med_id)
    if not oid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Medicine not found")
    if await db.stocks.find_one({"medicine_id": oid, "quantity": {"$gt": 0}}):
        raise HTTPException(status.HTTP_409_CONFLICT, "Medicine has stock and cannot be deleted")
    await db.medicines.delete_one({"_id": oid})
