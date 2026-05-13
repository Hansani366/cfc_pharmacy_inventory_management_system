from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..database import get_db
from ..deps import get_current_user
from ..models import doc_out
from ..schemas import LoginRequest, LoginResponse, UserOut
from ..security import create_access_token, verify_password

router = APIRouter()


@router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, db: AsyncIOMotorDatabase = Depends(get_db)) -> LoginResponse:
    user = await db.users.find_one({"email": body.email.lower()})
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    if not user.get("is_active", True):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account disabled")
    token = create_access_token(str(user["_id"]), {"role": user["role"]})
    return LoginResponse(access_token=token, user=UserOut(**_user_out(user)))


@router.get("/me", response_model=UserOut)
async def me(user: dict = Depends(get_current_user)) -> UserOut:
    return UserOut(**_user_out(user))


def _user_out(user: dict) -> dict:
    d = doc_out(user) or {}
    return {
        "id": d["id"],
        "email": d["email"],
        "full_name": d.get("full_name", ""),
        "role": d.get("role", "pharmacist"),
        "branch_id": d.get("branch_id"),
        "is_active": d.get("is_active", True),
    }
