"""Orders & reservations (Phase 2).

Three order types share one collection and status machine:
  - `otc`         — chat-placed order, OTC-flagged catalogue items ONLY.
                    pending → confirmed → ready → completed (or cancelled)
  - `rx`          — created ONLY by a customer accepting a pharmacist's quote
                    (see prescriptions.confirm_quote); carries `approved_by`.
                    Same status path as otc.
  - `reservation` — reserve-and-collect hold after an availability check.
                    held → collected (or expired / cancelled). Rx items may be
                    reserved but are flagged `requires_prescription_at_pickup`.

Compliance gates enforced here: OTC-only gate for chat orders, quantity caps
(`order_max_lines` × `order_max_line_qty`), and full status history with the
acting user. Completing/collecting an order deducts stock FEFO (earliest
expiry first) through the same atomic quantity-guard + `transactions` audit
pattern as /api/stock.
"""

import logging
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..config import settings
from ..database import get_db
from ..deps import get_current_user, require_admin, scope_branch
from ..models import doc_out, docs_out, next_reference, to_object_id
from ..schemas import AgentOrderIn, OrderStatusUpdate
from .agent import _resolve_branches
from .customers import upsert_customer

log = logging.getLogger("uvicorn.error")

router = APIRouter()


def _today_iso() -> str:
    return datetime.now(timezone.utc).date().isoformat()


# Allowed status transitions per order type.
_TRANSITIONS: dict[str, dict[str, set[str]]] = {
    "otc":         {"pending": {"confirmed", "cancelled"},
                    "confirmed": {"ready", "cancelled"},
                    "ready": {"completed", "cancelled"}},
    "rx":          {"pending": {"confirmed", "cancelled"},
                    "confirmed": {"ready", "cancelled"},
                    "ready": {"completed", "cancelled"}},
    "reservation": {"held": {"collected", "expired", "cancelled"}},
}


async def create_order_record(
    db: AsyncIOMotorDatabase,
    *,
    order_type: str,
    customer_phone: str,
    customer_name: str,
    branch_id,
    branch_name: str,
    items: list[dict],
    conversation_id: str,
    actor: dict,
    notes: str = "",
    prescription_id=None,
    prescription_reference: str | None = None,
    approved_by=None,
    approved_by_name: str | None = None,
) -> dict:
    """Shared order factory (used by the agent endpoint and by
    prescriptions.confirm_quote for rx orders). Returns the doc_out'd order."""
    now = datetime.now(timezone.utc)
    prefix = "RS" if order_type == "reservation" else "OD"
    reference = await next_reference(db, "orders", prefix)
    initial_status = "held" if order_type == "reservation" else "pending"
    doc = {
        "reference": reference,
        "order_type": order_type,
        "customer_phone": customer_phone,
        "customer_name": customer_name,
        "conversation_id": conversation_id,
        "branch_id": branch_id,
        "branch_name": branch_name,
        "items": items,
        "total": round(sum(i.get("line_total", 0) for i in items), 2),
        "status": initial_status,
        "fulfilment": "pickup",  # delivery arrives in Phase 4
        "notes": notes,
        "prescription_id": prescription_id,
        "prescription_reference": prescription_reference,
        "approved_by": approved_by,
        "approved_by_name": approved_by_name,
        "requires_prescription_at_pickup": any(not i.get("is_otc", False) for i in items),
        "hold_expires_at": (
            now + timedelta(hours=settings.reservation_hold_hours)
            if order_type == "reservation" else None
        ),
        "created_at": now,
        "updated_at": now,
        "history": [{"status": initial_status, "by": actor["_id"],
                     "by_name": actor.get("full_name"), "at": now, "note": ""}],
    }
    res = await db.orders.insert_one(doc)
    await upsert_customer(db, customer_phone, customer_name)
    return doc_out(await db.orders.find_one({"_id": res.inserted_id})) or {}


@router.post("/agent", status_code=status.HTTP_201_CREATED)
async def create_agent_order(
    body: AgentOrderIn,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(require_admin),  # the chat agent's service account
) -> dict:
    # --- quantity caps (compliance gate) ---
    if len(body.items) > settings.order_max_lines:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Too many items — chat orders are capped at {settings.order_max_lines} medicines",
        )
    for it in body.items:
        if it.quantity > settings.order_max_line_qty:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"Quantity for '{it.medicine}' exceeds the per-item cap of "
                f"{settings.order_max_line_qty} — larger quantities need the branch directly",
            )

    # --- branch must resolve to exactly one ---
    branch_oids, branch_docs = await _resolve_branches(db, body.branch)
    if not branch_oids:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No branch matched that name")
    if len(branch_oids) > 1:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Branch name is ambiguous: " + "; ".join(b.get("name", "?") for b in branch_docs[:5]),
        )
    branch = branch_docs[0]

    # --- each medicine must resolve to exactly one catalog row ---
    resolved: list[dict] = []
    for it in body.items:
        safe = re.escape(it.medicine.strip())
        filt = {"$or": [
            {"name": {"$regex": safe, "$options": "i"}},
            {"generic_name": {"$regex": safe, "$options": "i"}},
            {"sku": {"$regex": safe, "$options": "i"}},
        ]}
        meds = [m async for m in db.medicines.find(filt).limit(6)]
        if not meds:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"No medicine matched '{it.medicine}'")
        if len(meds) > 1:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"'{it.medicine}' is ambiguous — did you mean: "
                + "; ".join(m["name"] for m in meds[:5]),
            )
        resolved.append({"med": meds[0], "quantity": it.quantity})

    # --- OTC gate: chat orders may only contain OTC items ---
    if body.order_type == "otc":
        rx_items = [r["med"]["name"] for r in resolved if not r["med"].get("is_otc", False)]
        if rx_items:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Prescription-only items cannot be ordered directly: "
                + ", ".join(rx_items)
                + ". Ask the customer to send a photo of their prescription instead.",
            )

    # --- availability pre-check at the branch (non-expired, aggregated) ---
    for r in resolved:
        agg = [d async for d in db.stocks.aggregate([
            {"$match": {
                "medicine_id": r["med"]["_id"],
                "branch_id": branch["_id"],
                "quantity": {"$gt": 0},
                "expiry_date": {"$gt": _today_iso()},
            }},
            {"$group": {"_id": None, "qty": {"$sum": "$quantity"}}},
        ])]
        available = int(agg[0]["qty"]) if agg else 0
        if available < r["quantity"]:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"Only {available} of '{r['med']['name']}' available at {branch.get('name')} right now",
            )

    items = [{
        "medicine_id": r["med"]["_id"],
        "name": r["med"]["name"],
        "quantity": r["quantity"],
        "unit": r["med"].get("unit", "unit"),
        "unit_price": float(r["med"].get("price") or 0),
        "line_total": round(r["quantity"] * float(r["med"].get("price") or 0), 2),
        "is_otc": bool(r["med"].get("is_otc", False)),
    } for r in resolved]

    return await create_order_record(
        db,
        order_type=body.order_type,
        customer_phone=body.customer_phone.strip(),
        customer_name=body.customer_name.strip(),
        branch_id=branch["_id"],
        branch_name=branch.get("name", ""),
        items=items,
        conversation_id=body.conversation_id,
        actor=user,
        notes=body.notes,
    )


@router.get("")
async def list_orders(
    status_filter: str | None = Query(default=None, alias="status"),
    order_type: str | None = Query(default=None),
    branch_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> list[dict]:
    effective = scope_branch(branch_id, user)
    filt: dict = {}
    if effective:
        filt["branch_id"] = to_object_id(effective)
    if status_filter:
        filt["status"] = status_filter
    if order_type:
        filt["order_type"] = order_type
    rows = [o async for o in db.orders.find(filt).sort("created_at", -1).limit(limit)]
    return docs_out(rows)


@router.patch("/{order_id}")
async def update_order_status(
    order_id: str,
    body: OrderStatusUpdate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> dict:
    oid = to_object_id(order_id)
    if not oid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found")
    doc = await db.orders.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found")
    scope_branch(str(doc["branch_id"]), user)

    allowed = _TRANSITIONS.get(doc["order_type"], {}).get(doc["status"], set())
    if body.status not in allowed:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Cannot move a {doc['order_type']} order from '{doc['status']}' to '{body.status}'",
        )

    # Fulfilment deducts stock FEFO with the standard audit trail.
    if body.status in ("completed", "collected"):
        await _fefo_deduct_all(db, doc, user)

    now = datetime.now(timezone.utc)
    await db.orders.update_one(
        {"_id": oid},
        {
            "$set": {"status": body.status, "updated_at": now},
            "$push": {"history": {"status": body.status, "by": user["_id"],
                                  "by_name": user.get("full_name"), "at": now,
                                  "note": body.note}},
        },
    )
    return doc_out(await db.orders.find_one({"_id": oid})) or {}


async def _fefo_deduct_all(db: AsyncIOMotorDatabase, order: dict, user: dict) -> None:
    """Deduct every order line from stock, earliest-expiry batches first.

    Pre-checks aggregate availability per line and raises 409 before touching
    anything if any line can't be filled. (Not transactional across lines —
    acceptable for the demo; a production build would use a Mongo session.)
    """
    today = _today_iso()
    plan: list[tuple[dict, list[tuple[dict, int]]]] = []
    for line in order["items"]:
        if not line.get("medicine_id"):
            continue  # free-text rx quote line without a catalog link — branch handles manually
        remaining = int(line["quantity"])
        takes: list[tuple[dict, int]] = []
        cursor = db.stocks.find({
            "medicine_id": line["medicine_id"],
            "branch_id": order["branch_id"],
            "quantity": {"$gt": 0},
            "expiry_date": {"$gt": today},
        }).sort("expiry_date", 1)
        async for batch in cursor:
            if remaining <= 0:
                break
            take = min(remaining, int(batch["quantity"]))
            takes.append((batch, take))
            remaining -= take
        if remaining > 0:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"Insufficient stock to fulfil '{line['name']}' "
                f"(short by {remaining}) — restock or cancel the order",
            )
        plan.append((line, takes))

    now = datetime.now(timezone.utc)
    for line, takes in plan:
        for batch, take in takes:
            res = await db.stocks.find_one_and_update(
                {"_id": batch["_id"], "quantity": {"$gte": take}},
                {"$inc": {"quantity": -take}},
            )
            if not res:
                raise HTTPException(
                    status.HTTP_409_CONFLICT,
                    f"Stock for '{line['name']}' changed while fulfilling — retry",
                )
            await db.transactions.insert_one({
                "type": "out",
                "medicine_id": line["medicine_id"],
                "branch_id": order["branch_id"],
                "batch_no": batch["batch_no"],
                "quantity": take,
                "user_id": user["_id"],
                "related_branch_id": None,
                "note": f"Order {order['reference']} fulfilment",
                "created_at": now,
            })
