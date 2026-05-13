from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..database import get_db
from ..deps import get_current_user
from ..models import doc_out, docs_out, to_object_id
from ..schemas import CategoryIn, CategoryUpdate

router = APIRouter()


@router.get("")
async def list_categories(
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> list[dict]:
    cursor = db.categories.find().sort("name", 1)
    return docs_out([d async for d in cursor])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_category(
    body: CategoryIn,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> dict:
    if await db.categories.find_one({"name": body.name}):
        raise HTTPException(status.HTTP_409_CONFLICT, "Category already exists")
    res = await db.categories.insert_one(body.model_dump())
    return doc_out(await db.categories.find_one({"_id": res.inserted_id})) or {}


@router.put("/{cat_id}")
async def update_category(
    cat_id: str,
    body: CategoryUpdate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> dict:
    oid = to_object_id(cat_id)
    if not oid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Category not found")
    update = {k: v for k, v in body.model_dump().items() if v is not None}
    if not update:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No fields to update")
    res = await db.categories.update_one({"_id": oid}, {"$set": update})
    if not res.matched_count:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Category not found")
    return doc_out(await db.categories.find_one({"_id": oid})) or {}


@router.delete("/{cat_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    cat_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> None:
    oid = to_object_id(cat_id)
    if not oid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Category not found")
    if await db.medicines.find_one({"category_id": oid}):
        raise HTTPException(status.HTTP_409_CONFLICT, "Category is in use by medicines")
    await db.categories.delete_one({"_id": oid})
