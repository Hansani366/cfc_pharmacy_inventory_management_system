"""Read-only endpoints designed for an external chat agent.

The agent receives a natural-language question, resolves it to an availability
lookup, and renders a response. Existing /api/stock and /api/medicines work,
but return per-batch rows and require multiple round trips to resolve names →
ids → batches → aggregates. This module collapses that into one call with a
chat-friendly response shape.

Auth: reuses the existing bearer JWT and requires the `agent` role (or `admin`
for staff tests). These routes do not scope by branch, so the agent always sees
every branch. An agent account cannot call the staff routes (deps.py).
"""

import re
from datetime import UTC, datetime
from difflib import SequenceMatcher

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..database import get_db
from ..deps import require_agent
from ..models import to_object_id

router = APIRouter()


def _today_iso() -> str:
    return datetime.now(UTC).date().isoformat()


@router.get("/availability")
async def availability(
    q: str | None = Query(default=None, description="Medicine name, generic name, or SKU fragment"),
    branch: str | None = Query(
        default=None,
        description="Branch id, or a fragment of branch name / district",
    ),
    include_expired: bool = Query(
        default=False,
        description="If false (default), skip batches with expiry_date <= today",
    ),
    limit: int = Query(default=10, ge=1, le=50, description="Max medicines to return"),
    offset: int = Query(default=0, ge=0, description="Skip this many medicines (for pagination)"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _agent: dict = Depends(require_agent),
) -> dict:
    """Aggregate medicine availability for a chat agent.

    Provide at least one of `q` (medicine) or `branch`. Both may be names or
    ids — names are matched case-insensitively against multiple fields, so an
    agent can pass user-typed strings directly.

    `offset` lets the agent page through a long list (e.g. "show me the next
    25 medicines at Premium Kandy"). The response includes a `pagination`
    block with `total`, `has_more`, and the echoed `offset`/`limit`.
    """
    if not q and not branch:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Provide at least one of `q` (medicine) or `branch`",
        )

    branch_oids, branches_matched = await _resolve_branches(db, branch)
    if branch and not branch_oids:
        return {
            "query": {"medicine": q, "branch": branch, "include_expired": include_expired},
            "branches_searched": [],
            "matches": [],
            "pagination": {"offset": offset, "limit": limit, "returned": 0, "total": 0, "has_more": False},
            "note": "No branch matched the supplied identifier or name fragment.",
        }

    meds, meds_total = await _resolve_medicines(db, q, limit, offset)

    # Typo tolerance: when the exact (substring) match finds nothing, fall back
    # to fuzzy similarity over the catalog so "Panodol" still surfaces
    # "Panadol"-like rows. Results are flagged `match_type: "fuzzy"` so the
    # agent presents them as "did you mean…?" instead of confirming outright.
    match_type = "exact" if (q and meds) else None
    if q and not meds and meds_total == 0:
        meds, meds_total = await _fuzzy_resolve_medicines(db, q, limit, offset)
        if meds_total:
            match_type = "fuzzy"

    if q and not meds:
        return {
            "query": {"medicine": q, "branch": branch, "include_expired": include_expired, "match_type": None},
            "branches_searched": _branches_summary(branches_matched) if branch else None,
            "matches": [],
            "pagination": {"offset": offset, "limit": limit, "returned": 0, "total": meds_total, "has_more": False},
            "note": (
                "No more medicines at this offset." if meds_total and offset >= meds_total
                else "No medicine matched the supplied query, even with fuzzy matching."
            ),
        }

    # If only branch given (no q), fall back to "every medicine that has stock
    # in those branches" — bounded by limit.
    med_ids = [m["_id"] for m in meds] if meds else None

    stock_match: dict = {"quantity": {"$gt": 0}}
    if not include_expired:
        stock_match["expiry_date"] = {"$gt": _today_iso()}
    if med_ids is not None:
        stock_match["medicine_id"] = {"$in": med_ids}
    if branch_oids is not None:
        stock_match["branch_id"] = {"$in": branch_oids}

    pipeline = [
        {"$match": stock_match},
        {"$group": {
            "_id": {"m": "$medicine_id", "b": "$branch_id"},
            "quantity": {"$sum": "$quantity"},
            "batches_count": {"$sum": 1},
            "nearest_expiry": {"$min": "$expiry_date"},
        }},
    ]
    agg = [d async for d in db.stocks.aggregate(pipeline)]

    # Build per-medicine bucket of branch rows
    by_med: dict = {}
    seen_med_ids: set = set()
    seen_branch_ids: set = set()
    for row in agg:
        m_id = row["_id"]["m"]
        b_id = row["_id"]["b"]
        seen_med_ids.add(m_id)
        seen_branch_ids.add(b_id)
        by_med.setdefault(m_id, []).append({
            "branch_id": b_id,
            "quantity": int(row["quantity"]),
            "batches_count": int(row["batches_count"]),
            "nearest_expiry": row["nearest_expiry"],
        })

    # If no q was given we discovered medicines via the aggregation — fetch
    # their catalog rows now, capped by limit, ordered by total quantity desc.
    branch_only_total = 0
    if meds is None or not meds:
        if seen_med_ids:
            totals_sorted = sorted(
                ((m_id, sum(r["quantity"] for r in rows)) for m_id, rows in by_med.items()),
                key=lambda x: x[1],
                reverse=True,
            )
            branch_only_total = len(totals_sorted)
            page = totals_sorted[offset:offset + limit]
            top_ids = [t[0] for t in page]
            meds_by_id = {
                m["_id"]: m
                async for m in db.medicines.find({"_id": {"$in": top_ids}})
            }
            meds = [meds_by_id[i] for i in top_ids if i in meds_by_id]
        else:
            meds = []

    branch_lookup = {
        b["_id"]: b
        async for b in db.branches.find({"_id": {"$in": list(seen_branch_ids)}})
    }

    matches: list[dict] = []
    for m in meds:
        rows = by_med.get(m["_id"], [])
        out_rows: list[dict] = []
        for r in rows:
            br = branch_lookup.get(r["branch_id"])
            if not br:
                continue
            qty = r["quantity"]
            reorder = int(m.get("reorder_level") or 0)
            out_rows.append({
                "branch_id": str(r["branch_id"]),
                "branch_name": br.get("name"),
                "district": br.get("district"),
                "quantity": qty,
                "batches_count": r["batches_count"],
                "nearest_expiry": r["nearest_expiry"],
                "below_reorder": qty <= reorder if reorder else False,
            })
        out_rows.sort(key=lambda x: x["quantity"], reverse=True)
        total_qty = sum(r["quantity"] for r in out_rows)
        matches.append({
            "medicine": {
                "id": str(m["_id"]),
                "name": m.get("name"),
                "generic_name": m.get("generic_name"),
                "sku": m.get("sku"),
                "manufacturer": m.get("manufacturer"),
                "unit": m.get("unit"),
                "price": m.get("price"),
                "reorder_level": m.get("reorder_level"),
                "is_otc": bool(m.get("is_otc", False)),
            },
            "summary": {
                "total_quantity": total_qty,
                "branch_count": len(out_rows),
                "in_stock": total_qty > 0,
            },
            "branches": out_rows,
        })

    total = meds_total if q else branch_only_total
    returned = len(matches)
    out = {
        "query": {"medicine": q, "branch": branch, "include_expired": include_expired, "match_type": match_type},
        "branches_searched": _branches_summary(branches_matched) if branch else None,
        "matches": matches,
        "pagination": {
            "offset": offset,
            "limit": limit,
            "returned": returned,
            "total": total,
            "has_more": (offset + returned) < total,
        },
    }
    if match_type == "fuzzy":
        out["note"] = (
            f"No exact catalog match for '{q}' — showing the closest fuzzy "
            "matches. Confirm the intended medicine with the customer before "
            "stating availability."
        )
    return out


@router.get("/branches")
async def list_branches_for_agent(
    q: str | None = Query(default=None, description="Fragment of branch name or district"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _agent: dict = Depends(require_agent),
) -> list[dict]:
    """Lean branch list for an agent that needs to resolve a user-uttered branch name.

    Mirrors `/api/branches` but supports a fuzzy `q` and trims the payload to
    fields useful for natural-language matching.
    """
    filt: dict = {}
    if q:
        tokens = [t for t in q.strip().split() if t]
        if tokens:
            token_clauses = [
                {"$or": [
                    {"name":     {"$regex": re.escape(t), "$options": "i"}},
                    {"district": {"$regex": re.escape(t), "$options": "i"}},
                ]}
                for t in tokens
            ]
            filt = token_clauses[0] if len(token_clauses) == 1 else {"$and": token_clauses}
    rows = [b async for b in db.branches.find(filt).sort("name", 1)]
    return [
        {
            "id": str(b["_id"]),
            "name": b.get("name"),
            "district": b.get("district"),
            "is_active": b.get("is_active", True),
            "branch_type": b.get("branch_type"),
            "opening_hours": b.get("opening_hours"),
            "services": b.get("services") or [],
            "phone": b.get("phone"),
            "address": b.get("address"),
        }
        for b in rows
    ]


@router.get("/orders")
async def order_status_for_agent(
    phone: str = Query(min_length=7, description="Customer phone (WhatsApp number or the caller ID of a voice call)"),
    reference: str | None = Query(default=None, description="OD-/RS-/RX- reference"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _agent: dict = Depends(require_agent),
) -> dict:
    """Chat-friendly status lookup: a customer's recent orders, reservations
    and prescriptions — or one specific reference. The phone is always
    required and must match, so one customer can never read another's records.
    Quoted prescriptions include the full quote so the agent can present it
    for confirmation."""
    ref = (reference or "").strip().upper()

    def _order_lean(o: dict) -> dict:
        return {
            "reference": o.get("reference"),
            "kind": "order" if o.get("order_type") != "reservation" else "reservation",
            "order_type": o.get("order_type"),
            "status": o.get("status"),
            "branch_name": o.get("branch_name"),
            "items": [{"name": i.get("name"), "quantity": i.get("quantity"), "unit": i.get("unit")}
                      for i in (o.get("items") or [])],
            "total_lkr": o.get("total"),
            "requires_prescription_at_pickup": o.get("requires_prescription_at_pickup", False),
            "hold_expires_at": (o.get("hold_expires_at").isoformat()
                                if o.get("hold_expires_at") else None),
            "prescription_reference": o.get("prescription_reference"),
            "created_at": o.get("created_at").isoformat() if o.get("created_at") else None,
        }

    def _rx_lean(p: dict) -> dict:
        quote = p.get("quote") or None
        return {
            "reference": p.get("reference"),
            "kind": "prescription",
            "status": p.get("status"),
            "branch_name": p.get("branch_name"),
            "rejected_reason": p.get("rejected_reason") or None,
            "order_reference": p.get("order_reference"),
            "quote": ({
                "items": [{"name": i.get("name"), "quantity": i.get("quantity"),
                           "unit_price": i.get("unit_price"), "line_total": i.get("line_total")}
                          for i in quote.get("items", [])],
                "total_lkr": quote.get("total"),
                "note": quote.get("note"),
                "quoted_by_name": quote.get("quoted_by_name"),
            } if quote else None),
            "created_at": p.get("created_at").isoformat() if p.get("created_at") else None,
        }

    if ref:
        if ref.startswith("RX"):
            p = await db.prescriptions.find_one({"reference": ref, "customer_phone": phone})
            return {"results": [_rx_lean(p)] if p else [],
                    "note": None if p else "No prescription with that reference for this customer."}
        o = await db.orders.find_one({"reference": ref, "customer_phone": phone})
        return {"results": [_order_lean(o)] if o else [],
                "note": None if o else "No order with that reference for this customer."}

    orders = [o async for o in db.orders.find({"customer_phone": phone})
              .sort("created_at", -1).limit(10)]
    rxs = [p async for p in db.prescriptions.find({"customer_phone": phone})
           .sort("created_at", -1).limit(5)]
    results = [_order_lean(o) for o in orders] + [_rx_lean(p) for p in rxs]
    return {
        "results": results,
        "note": None if results else "No orders or prescriptions found for this customer yet.",
    }


# ---------- helpers ----------

async def _resolve_branches(
    db: AsyncIOMotorDatabase, branch: str | None,
) -> tuple[list | None, list[dict]]:
    """Returns (list-of-ObjectIds-or-None, matched-branch-docs).

    None means "no branch filter" (caller did not specify branch). An empty
    list means "the caller specified a branch but nothing matched".
    """
    if not branch:
        return None, []
    b_oid = to_object_id(branch)
    if b_oid is not None:
        docs = [b async for b in db.branches.find({"_id": b_oid})]
    else:
        # Tokenize so "Premium Kandy" matches "Kandy (CFC Healthcare Premium
        # Pharmacy)" — every whitespace-separated token must appear somewhere
        # in name OR district (any order).
        tokens = [t for t in branch.strip().split() if t]
        if not tokens:
            return [], []
        token_clauses = [
            {"$or": [
                {"name":     {"$regex": re.escape(t), "$options": "i"}},
                {"district": {"$regex": re.escape(t), "$options": "i"}},
            ]}
            for t in tokens
        ]
        filt = token_clauses[0] if len(token_clauses) == 1 else {"$and": token_clauses}
        docs = [b async for b in db.branches.find(filt).sort("name", 1)]
    return [b["_id"] for b in docs], docs


async def _resolve_medicines(
    db: AsyncIOMotorDatabase, q: str | None, limit: int, offset: int = 0,
) -> tuple[list[dict], int]:
    """Returns (page of catalog rows, total count matching `q`).

    When `q` is None, this returns ([], 0) — the branch-only path in the
    caller handles pagination from the stock aggregation instead.
    """
    if not q:
        return [], 0
    safe = re.escape(q.strip())
    filt = {"$or": [
        {"name": {"$regex": safe, "$options": "i"}},
        {"generic_name": {"$regex": safe, "$options": "i"}},
        {"sku": {"$regex": safe, "$options": "i"}},
    ]}
    total = await db.medicines.count_documents(filt)
    cursor = db.medicines.find(filt).sort("name", 1).skip(offset).limit(limit)
    rows = [m async for m in cursor]
    return rows, total


_FUZZY_THRESHOLD = 0.72


def _similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


async def _fuzzy_resolve_medicines(
    db: AsyncIOMotorDatabase, q: str, limit: int, offset: int = 0,
) -> tuple[list[dict], int]:
    """Closest catalog rows by string similarity, for typo'd queries.

    Scores `q` against the full name, the generic name, and each word of both
    (so "panodol" ≈ the "Panadol" token even inside "Panadol Extra 500mg").
    The catalog is small enough to scan in-process; revisit if it grows past
    a few tens of thousands of rows.
    """
    qn = q.strip().lower()
    if len(qn) < 3:
        return [], 0
    scored: list[tuple[float, object]] = []
    async for m in db.medicines.find({}, {"name": 1, "generic_name": 1}):
        best = 0.0
        for field in ("name", "generic_name"):
            val = (m.get(field) or "").lower()
            if not val:
                continue
            best = max(best, _similarity(qn, val))
            for tok in val.split():
                best = max(best, _similarity(qn, tok))
        if best >= _FUZZY_THRESHOLD:
            scored.append((best, m["_id"]))
    scored.sort(key=lambda t: t[0], reverse=True)
    total = len(scored)
    page_ids = [mid for _, mid in scored[offset:offset + limit]]
    if not page_ids:
        return [], total
    by_id = {m["_id"]: m async for m in db.medicines.find({"_id": {"$in": page_ids}})}
    return [by_id[i] for i in page_ids if i in by_id], total


def _branches_summary(docs: list[dict]) -> list[dict]:
    return [
        {"id": str(b["_id"]), "name": b.get("name"), "district": b.get("district")}
        for b in docs
    ]
