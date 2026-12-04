from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import close_mongo_connection, connect_to_mongo, get_db
from .routers import (
    agent,
    auth,
    branches,
    categories,
    customers,
    dashboard,
    feedback,
    medicines,
    orders,
    prescriptions,
    stock,
    suppliers,
    transfers,
    users,
)
from .seed import downgrade_agent_account, seed_if_empty


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await connect_to_mongo()
    await seed_if_empty(get_db())
    await downgrade_agent_account(get_db())
    yield
    await close_mongo_connection()


# Phase 2: the IMS demo grew into a general operations platform — inventory
# plus customers, prescriptions, orders/reservations and feedback.
app = FastAPI(title="CFC Pharmacy Operations Platform API", version="2.0.0", lifespan=lifespan)

# CORS — nginx proxies same-origin in prod, but allow * for dev convenience.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(branches.router, prefix="/api/branches", tags=["branches"])
app.include_router(categories.router, prefix="/api/categories", tags=["categories"])
app.include_router(suppliers.router, prefix="/api/suppliers", tags=["suppliers"])
app.include_router(medicines.router, prefix="/api/medicines", tags=["medicines"])
app.include_router(stock.router, prefix="/api/stock", tags=["stock"])
app.include_router(transfers.router, prefix="/api/transfers", tags=["transfers"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["dashboard"])
app.include_router(agent.router, prefix="/api/agent", tags=["agent"])
app.include_router(feedback.router, prefix="/api/feedback", tags=["feedback"])
app.include_router(customers.router, prefix="/api/customers", tags=["customers"])
app.include_router(prescriptions.router, prefix="/api/prescriptions", tags=["prescriptions"])
app.include_router(orders.router, prefix="/api/orders", tags=["orders"])
