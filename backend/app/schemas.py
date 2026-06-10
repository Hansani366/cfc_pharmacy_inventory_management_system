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
    # False = prescription-only. Gates which items a chat customer can order
    # directly; Rx items only flow through the pharmacist-reviewed
    # prescription workflow.
    is_otc: bool = False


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
    is_otc: Optional[bool] = None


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


# ---------- Customers (Phase 2) ----------

class CustomerConsentUpdate(BaseModel):
    prescription_storage: Optional[bool] = None
    reminders: Optional[bool] = None
    marketing: Optional[bool] = None


# ---------- Prescriptions (Phase 2) ----------

class PrescriptionAgentIn(BaseModel):
    """Chat-agent prescription intake. The image arrives base64-encoded and is
    encrypted at rest; `consent` MUST be true (the agent captures it in chat)."""
    customer_phone: str = Field(min_length=7)
    customer_name: str = ""
    branch: str = Field(min_length=2, description="Branch name fragment or id")
    image_base64: str = Field(min_length=100)
    image_mime: str = "image/jpeg"
    conversation_id: str = ""
    notes: str = ""
    consent: bool = False


class QuoteItemIn(BaseModel):
    name: str
    quantity: int = Field(gt=0)
    unit_price: float = Field(ge=0)
    medicine_id: Optional[str] = None


class PrescriptionActionIn(BaseModel):
    """Pharmacist console actions on a prescription."""
    action: Literal["start_review", "quote", "reject"]
    items: list[QuoteItemIn] = []   # required for action == "quote"
    note: str = ""
    reason: str = ""                # required for action == "reject"


class PrescriptionConfirmIn(BaseModel):
    """Customer's response to a quote, relayed by the chat agent."""
    accept: bool
    customer_phone: str = Field(min_length=7)


# ---------- Orders & reservations (Phase 2) ----------

class OrderItemIn(BaseModel):
    medicine: str = Field(min_length=2, description="Medicine name/SKU as the customer said it")
    quantity: int = Field(gt=0)


class AgentOrderIn(BaseModel):
    """Chat-agent order intake (OTC order or reserve-and-collect)."""
    order_type: Literal["otc", "reservation"]
    customer_phone: str = Field(min_length=7)
    customer_name: str = ""
    branch: str = Field(min_length=2)
    items: list[OrderItemIn] = Field(min_length=1)
    conversation_id: str = ""
    notes: str = ""


class OrderStatusUpdate(BaseModel):
    status: Literal["confirmed", "ready", "completed", "collected", "expired", "cancelled"]
    note: str = ""
