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


def doc_out(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert a Mongo document into a JSON-serializable dict."""
    if doc is None:
        return None
    out: dict[str, Any] = {}
    for k, v in doc.items():
        if k == "_id":
            out["id"] = str(v)
        elif isinstance(v, ObjectId):
            out[k] = str(v)
        elif isinstance(v, datetime):
            out[k] = v.isoformat()
        elif isinstance(v, date):
            out[k] = v.isoformat()
        else:
            out[k] = v
    # don't leak the password hash
    out.pop("password_hash", None)
    return out


def docs_out(docs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [d for d in (doc_out(x) for x in docs) if d is not None]
