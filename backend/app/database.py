from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING

from .config import settings


class _DB:
    client: AsyncIOMotorClient | None = None
    db: AsyncIOMotorDatabase | None = None


_state = _DB()


def get_db() -> AsyncIOMotorDatabase:
    if _state.db is None:
        raise RuntimeError("Database not initialized. Call connect_to_mongo() first.")
    return _state.db


async def connect_to_mongo() -> None:
    _state.client = AsyncIOMotorClient(settings.mongo_uri)
    _state.db = _state.client[settings.mongo_db]
    await _ensure_indexes(_state.db)


async def close_mongo_connection() -> None:
    if _state.client is not None:
        _state.client.close()
        _state.client = None
        _state.db = None


async def _ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    await db.users.create_index([("email", ASCENDING)], unique=True)
    await db.branches.create_index([("name", ASCENDING)], unique=True)
    await db.categories.create_index([("name", ASCENDING)], unique=True)
    await db.medicines.create_index([("sku", ASCENDING)], unique=True)
    await db.medicines.create_index([("name", ASCENDING)])
    await db.stocks.create_index(
        [("medicine_id", ASCENDING), ("branch_id", ASCENDING), ("batch_no", ASCENDING)],
        unique=True,
    )
    await db.stocks.create_index([("branch_id", ASCENDING)])
    await db.stocks.create_index([("expiry_date", ASCENDING)])
    await db.transactions.create_index([("created_at", ASCENDING)])
    await db.transactions.create_index([("branch_id", ASCENDING)])
    await db.feedback.create_index([("reference", ASCENDING)], unique=True)
    await db.feedback.create_index([("status", ASCENDING), ("created_at", ASCENDING)])
    # Phase 2: customers, prescriptions, orders
    await db.customers.create_index([("phone", ASCENDING)], unique=True)
    await db.prescriptions.create_index([("reference", ASCENDING)], unique=True)
    await db.prescriptions.create_index([("status", ASCENDING), ("created_at", ASCENDING)])
    await db.prescriptions.create_index([("customer_phone", ASCENDING)])
    await db.prescriptions.create_index([("branch_id", ASCENDING)])
    await db.prescription_images.create_index([("prescription_id", ASCENDING)])
    # Retention: encrypted images are purged automatically at purge_at; the
    # prescription record itself is retained (audit trail).
    await db.prescription_images.create_index([("purge_at", ASCENDING)], expireAfterSeconds=0)
    await db.orders.create_index([("reference", ASCENDING)], unique=True)
    await db.orders.create_index([("status", ASCENDING), ("created_at", ASCENDING)])
    await db.orders.create_index([("customer_phone", ASCENDING)])
    await db.orders.create_index([("branch_id", ASCENDING)])
