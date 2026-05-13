from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..database import get_db
from ..deps import get_current_user
from ..models import doc_out, docs_out, to_object_id
from ..schemas import SupplierIn, SupplierUpdate

router = APIRouter()


@router.get("")
async def list_suppliers(
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> list[dict]:
    cursor = db.suppliers.find().sort("name", 1)
    return docs_out([d async for d in cursor])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_supplier(
    body: SupplierIn,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> dict:
    res = await db.suppliers.insert_one(body.model_dump())
    return doc_out(await db.suppliers.find_one({"_id": res.inserted_id})) or {}


@router.put("/{supplier_id}")
async def update_supplier(
    supplier_id: str,
    body: SupplierUpdate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> dict:
    oid = to_object_id(supplier_id)
    if not oid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Supplier not found")
    update = {k: v for k, v in body.model_dump().items() if v is not None}
    if not update:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No fields to update")
    res = await db.suppliers.update_one({"_id": oid}, {"$set": update})
    if not res.matched_count:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Supplier not found")
    return doc_out(await db.suppliers.find_one({"_id": oid})) or {}


@router.delete("/{supplier_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_supplier(
    supplier_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> None:
    oid = to_object_id(supplier_id)
    if not oid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Supplier not found")
    await db.suppliers.delete_one({"_id": oid})
