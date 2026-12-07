"""Shared helpers for serializing Mongo documents to/from JSON.

We don't define heavy Pydantic models for stored documents — Motor returns dicts
and we pass them through `doc_out` which converts ObjectIds to strings.
"""

from datetime import date, datetime
from typing import Any

from bson import ObjectId


def to_object_id(value: str | ObjectId | None) -> ObjectId | None:
    if value is None:
        return None
    if isinstance(value, ObjectId):
        return value
    if isinstance(value, str) and ObjectId.is_valid(value):
        return ObjectId(value)
    return None


def _value_out(v: Any) -> Any:
    """Convert one value, and any ObjectId or date nested inside it (for
    example `history[].by`), into something JSON can hold."""
    if isinstance(v, ObjectId):
        return str(v)
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, dict):
        return {k: _value_out(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_value_out(x) for x in v]
    return v


def doc_out(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert a Mongo document into a JSON-serializable dict."""
    if doc is None:
        return None
    out: dict[str, Any] = {}
    for k, v in doc.items():
        if k == "_id":
            out["id"] = str(v)
        else:
            out[k] = _value_out(v)
    # don't leak the password hash
    out.pop("password_hash", None)
    return out


def docs_out(docs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [d for d in (doc_out(x) for x in docs) if d is not None]


async def next_reference(db, counter_name: str, prefix: str) -> str:
    """Sequential human-friendly reference (e.g. RX-00042) via an atomic
    `$inc` on the shared `counters` collection."""
    from pymongo import ReturnDocument

    counter = await db.counters.find_one_and_update(
        {"_id": counter_name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return f"{prefix}-{int(counter['seq']):05d}"
