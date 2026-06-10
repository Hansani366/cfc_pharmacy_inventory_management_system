from datetime import date, datetime
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, BeforeValidator, Field


def _normalize_email(v: object) -> str:
    """Light email check — must contain '@' and a dot in the domain. Stored lower-cased.

    Pydantic's EmailStr (via email-validator) rejects reserved TLDs like `.local`,
    which would block our default seeded accounts. For an internal pharmacy app we
    only need a unique identifier, not RFC deliverability.
    """
    if not isinstance(v, str):
        raise ValueError("email must be a string")
    s = v.strip().lower()
    if "@" not in s or "." not in s.split("@", 1)[1] or len(s) < 5:
        raise ValueError("invalid email")
    return s


Email = Annotated[str, BeforeValidator(_normalize_email)]


# ---------- Auth ----------

class LoginRequest(BaseModel):
    email: Email
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    role: Literal["admin", "pharmacist"]
    branch_id: Optional[str] = None
    is_active: bool = True


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Users ----------

class UserCreate(BaseModel):
    email: Email
    password: str = Field(min_length=6)
    full_name: str
    role: Literal["admin", "pharmacist"]
    branch_id: Optional[str] = None
    is_active: bool = True


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[Literal["admin", "pharmacist"]] = None
    branch_id: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=6)


# ---------- Branches ----------

class BranchIn(BaseModel):
    name: str
    address: str = ""
    phone: str = ""
    manager_name: str = ""
    is_active: bool = True
    branch_type: Literal["mega", "premium", "supermarket"] = "supermarket"
    opening_hours: str = ""
    services: list[str] = []


class BranchUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    manager_name: Optional[str] = None
    is_active: Optional[bool] = None
    branch_type: Optional[Literal["mega", "premium", "supermarket"]] = None
    opening_hours: Optional[str] = None
    services: Optional[list[str]] = None


# ---------- Categories ----------

class CategoryIn(BaseModel):
    name: str
    description: str = ""


class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


# ---------- Suppliers ----------

class SupplierIn(BaseModel):
    name: str
    contact_person: str = ""
    phone: str = ""
    email: str = ""
    address: str = ""


class SupplierUpdate(BaseModel):
    name: Optional[str] = None
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None


# ---------- Medicines ----------

class MedicineIn(BaseModel):
    name: str
    generic_name: str = ""
    sku: str
    category_id: Optional[str] = None
    manufacturer: str = ""
    unit: str = "unit"
    price: float = 0.0
    reorder_level: int = 10
    description: str = ""


class MedicineUpdate(BaseModel):
    name: Optional[str] = None
    generic_name: Optional[str] = None
    sku: Optional[str] = None
    category_id: Optional[str] = None
    manufacturer: Optional[str] = None
    unit: Optional[str] = None
    price: Optional[float] = None
    reorder_level: Optional[int] = None
    description: Optional[str] = None


# ---------- Stock ----------

class StockInRequest(BaseModel):
    medicine_id: str
    branch_id: str
    batch_no: str
    expiry_date: date
    quantity: int = Field(gt=0)
    cost_price: float = 0.0
    supplier_id: Optional[str] = None
    note: str = ""


class StockOutRequest(BaseModel):
    medicine_id: str
    branch_id: str
    batch_no: str
    quantity: int = Field(gt=0)
    note: str = ""


# ---------- Feedback / customer tickets ----------

class FeedbackIn(BaseModel):
    category: Literal["complaint", "feedback", "suggestion", "quality_issue", "other"]
    message: str = Field(min_length=3)
    customer_name: str = ""
    customer_phone: str = ""
    branch: str = ""           # free-text branch name as the customer said it
    conversation_id: str = ""  # Chatwoot conversation reference, if chat-originated
    source: Literal["chat", "web", "phone", "in_store"] = "chat"


class FeedbackUpdate(BaseModel):
    status: Optional[Literal["open", "in_progress", "resolved"]] = None
    resolution_note: Optional[str] = None


# ---------- Transfers ----------

class TransferRequest(BaseModel):
    medicine_id: str
    batch_no: str
    from_branch_id: str
    to_branch_id: str
    quantity: int = Field(gt=0)
    note: str = ""
