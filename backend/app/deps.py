from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from .database import get_db
from .models import to_object_id
from .security import decode_access_token


async def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token")
    oid = to_object_id(payload["sub"])
    if oid is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token subject")
    user = await db.users.find_one({"_id": oid})
    if not user or not user.get("is_active", True):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or inactive")
    return user


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user.get("role") != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin privileges required")
    return user


def scope_branch(requested: str | None, user: dict) -> str | None:
    """Return the branch_id a user is permitted to query.

    - Admin: returns the requested branch_id as-is (None means "all branches").
    - Pharmacist: forces their own branch_id, rejecting any mismatch.
    """
    if user.get("role") == "admin":
        return requested
    own = user.get("branch_id")
    if own is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "User has no branch assigned")
    own_str = str(own)
    if requested and str(requested) != own_str:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Cannot access other branches")
    return own_str
