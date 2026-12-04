from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from .database import get_db
from .models import to_object_id
from .security import decode_access_token

# Roles. An "agent" account is the service account of the chat or the voice AI
# agent (SRS FR-049 and FR-071). It may call only the routes that use
# require_agent or get_any_user. Every other route refuses it, so a leaked agent
# token cannot change stock or users (least privilege).
AGENT_ROLE = "agent"


async def get_any_user(
    authorization: Annotated[str | None, Header()] = None,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    """Any active account, agent accounts included. Use it only where an agent is allowed."""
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


async def get_current_user(user: dict = Depends(get_any_user)) -> dict:
    """A staff member (admin or pharmacist). Agent accounts are refused."""
    if user.get("role") == AGENT_ROLE:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Agent accounts can only use the agent API")
    return user


def require_agent(user: dict = Depends(get_any_user)) -> dict:
    """The agent API: agent service accounts. Admins too, so staff can test the tools."""
    if user.get("role") not in (AGENT_ROLE, "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Agent or admin account required")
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
