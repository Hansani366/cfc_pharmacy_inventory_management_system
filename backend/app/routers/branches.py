from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models import doc_out, docs_out, to_object_id
from ..schemas import BranchIn, BranchUpdate

router = APIRouter()


@router.get("")
async def list_branches(
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> list[dict]:
    # Everyone can list branches (needed for the UI selector); pharmacists just
    # rarely use it. Could restrict to their own, but keeping it open is simpler.
    cursor = db.branches.find().sort("name", 1)
    return docs_out([d async for d in cursor])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_branch(
    body: BranchIn,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> dict:
    if await db.branches.find_one({"name": body.name}):
        raise HTTPException(status.HTTP_409_CONFLICT, "Branch name already exists")
    doc = body.model_dump() | {"created_at": datetime.now(timezone.utc)}
    res = await db.branches.insert_one(doc)
    return doc_out(await db.branches.find_one({"_id": res.inserted_id})) or {}


@router.put("/{branch_id}")
async def update_branch(
    branch_id: str,
    body: BranchUpdate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> dict:
    oid = to_object_id(branch_id)
    if not oid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Branch not found")
    update = {k: v for k, v in body.model_dump().items() if v is not None}
    if not update:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No fields to update")
    res = await db.branches.update_one({"_id": oid}, {"$set": update})
    if not res.matched_count:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Branch not found")
    return doc_out(await db.branches.find_one({"_id": oid})) or {}


@router.delete("/{branch_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_branch(
    branch_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> None:
    oid = to_object_id(branch_id)
    if not oid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Branch not found")
    # Prevent deletion if there is stock attached
    if await db.stocks.find_one({"branch_id": oid, "quantity": {"$gt": 0}}):
        raise HTTPException(status.HTTP_409_CONFLICT, "Branch has stock and cannot be deleted")
    await db.branches.delete_one({"_id": oid})
