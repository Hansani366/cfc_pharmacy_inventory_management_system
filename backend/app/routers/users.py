from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..database import get_db
from ..deps import require_admin
from ..models import doc_out, docs_out, to_object_id
from ..schemas import UserCreate, UserUpdate
from ..security import hash_password

router = APIRouter()


@router.get("")
async def list_users(
    db: AsyncIOMotorDatabase = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> list[dict]:
    cursor = db.users.find().sort("email", 1)
    return docs_out([d async for d in cursor])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_user(
    body: UserCreate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> dict:
    email = body.email.lower()
    if await db.users.find_one({"email": email}):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already in use")
    branch_oid = None
    if body.role == "pharmacist":
        if not body.branch_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Pharmacist must have a branch")
        branch_oid = to_object_id(body.branch_id)
        if not branch_oid or not await db.branches.find_one({"_id": branch_oid}):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid branch")
    doc = {
        "email": email,
        "password_hash": hash_password(body.password),
        "full_name": body.full_name,
        "role": body.role,
        "branch_id": branch_oid,
        "is_active": body.is_active,
        "created_at": datetime.now(timezone.utc),
    }
    res = await db.users.insert_one(doc)
    return doc_out(await db.users.find_one({"_id": res.inserted_id})) or {}


@router.put("/{user_id}")
async def update_user(
    user_id: str,
    body: UserUpdate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> dict:
    oid = to_object_id(user_id)
    if not oid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    update: dict = {}
    if body.full_name is not None:
        update["full_name"] = body.full_name
    if body.role is not None:
        update["role"] = body.role
    if body.branch_id is not None:
        update["branch_id"] = to_object_id(body.branch_id)
    if body.is_active is not None:
        update["is_active"] = body.is_active
    if body.password:
        update["password_hash"] = hash_password(body.password)
    if not update:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No fields to update")
    res = await db.users.update_one({"_id": oid}, {"$set": update})
    if not res.matched_count:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return doc_out(await db.users.find_one({"_id": oid})) or {}


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    admin: dict = Depends(require_admin),
) -> None:
    oid = to_object_id(user_id)
    if not oid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if oid == admin["_id"]:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot delete yourself")
    await db.users.delete_one({"_id": oid})
