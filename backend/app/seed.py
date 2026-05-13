import logging
from datetime import datetime, timedelta, timezone

from motor.motor_asyncio import AsyncIOMotorDatabase

from .config import settings
from .security import hash_password

log = logging.getLogger("uvicorn.error")


async def seed_if_empty(db: AsyncIOMotorDatabase) -> None:
    if await db.users.count_documents({}) > 0:
        return

    log.info("Seeding initial data (first run)...")

    now = datetime.now(timezone.utc)

    # Branches
    branches = [
        {"name": "Main Branch — Colombo", "address": "1 Galle Rd, Colombo 03",
         "phone": "+94 11 234 5678", "manager_name": "Nimal Perera",
         "is_active": True, "created_at": now},
        {"name": "Branch 2 — Kandy", "address": "44 Peradeniya Rd, Kandy",
         "phone": "+94 81 222 1234", "manager_name": "Saman Jayasinghe",
         "is_active": True, "created_at": now},
    ]
    res = await db.branches.insert_many(branches)
    main_branch_id, kandy_branch_id = res.inserted_ids

    # Users
    users = [
        {"email": settings.admin_email, "password_hash": hash_password(settings.admin_password),
         "full_name": "System Administrator", "role": "admin", "branch_id": None,
         "is_active": True, "created_at": now},
        {"email": "main@pharmacy.local", "password_hash": hash_password(settings.pharmacist_password),
         "full_name": "Main Branch Pharmacist", "role": "pharmacist",
         "branch_id": main_branch_id, "is_active": True, "created_at": now},
        {"email": "kandy@pharmacy.local", "password_hash": hash_password(settings.pharmacist_password),
         "full_name": "Kandy Branch Pharmacist", "role": "pharmacist",
         "branch_id": kandy_branch_id, "is_active": True, "created_at": now},
    ]
    await db.users.insert_many(users)

    # Categories
    cats = [
        {"name": "Tablets", "description": "Oral tablets and capsules"},
        {"name": "Syrups", "description": "Liquid oral medications"},
        {"name": "Injections", "description": "Injectable medications"},
        {"name": "Topicals", "description": "Creams, ointments, drops"},
        {"name": "Devices", "description": "Medical devices and supplies"},
    ]
    cat_res = await db.categories.insert_many(cats)
    cat_ids = {c["name"]: i for c, i in zip(cats, cat_res.inserted_ids)}

    # Suppliers
    suppliers = [
        {"name": "MediSupply Lanka", "contact_person": "R. Fernando",
         "phone": "+94 11 555 0001", "email": "sales@medisupply.lk",
         "address": "12 Industrial Estate, Biyagama"},
        {"name": "PharmaTrade Ltd", "contact_person": "K. de Silva",
         "phone": "+94 11 555 0002", "email": "orders@pharmatrade.lk",
         "address": "88 Negombo Rd, Wattala"},
        {"name": "Global Health Distributors", "contact_person": "A. Wijesinghe",
         "phone": "+94 11 555 0003", "email": "hello@ghd.lk",
         "address": "5 Park Street, Colombo 02"},
    ]
    sup_res = await db.suppliers.insert_many(suppliers)
    sup_ids = list(sup_res.inserted_ids)

    # Medicines
    meds_def = [
        ("Paracetamol 500mg", "Paracetamol", "PCM500", "Tablets", "Acme Pharma", "tablet", 5.0, 100),
        ("Amoxicillin 250mg", "Amoxicillin", "AMX250", "Tablets", "Acme Pharma", "capsule", 12.0, 50),
        ("Ibuprofen 400mg", "Ibuprofen", "IBU400", "Tablets", "BioCare", "tablet", 8.0, 80),
        ("Cetirizine 10mg", "Cetirizine", "CET010", "Tablets", "BioCare", "tablet", 4.0, 60),
        ("Metformin 500mg", "Metformin", "MET500", "Tablets", "Acme Pharma", "tablet", 6.0, 100),
        ("Atorvastatin 10mg", "Atorvastatin", "ATV010", "Tablets", "HealPlus", "tablet", 15.0, 40),
        ("Cough Syrup 100ml", "Dextromethorphan", "CGH100", "Syrups", "BioCare", "bottle", 220.0, 20),
        ("Paracetamol Syrup 60ml", "Paracetamol", "PCMSYR", "Syrups", "Acme Pharma", "bottle", 180.0, 25),
        ("ORS Sachet", "Oral Rehydration Salts", "ORS001", "Syrups", "HealPlus", "sachet", 45.0, 50),
        ("Vitamin B Complex Syrup", "Vit B Complex", "VBC100", "Syrups", "BioCare", "bottle", 320.0, 15),
        ("Insulin Regular 10ml", "Insulin", "INS010", "Injections", "MediCorp", "vial", 1400.0, 10),
        ("Diclofenac 75mg Injection", "Diclofenac", "DIC075", "Injections", "HealPlus", "ampoule", 55.0, 25),
        ("Hydrocortisone 1% Cream", "Hydrocortisone", "HC1CRM", "Topicals", "BioCare", "tube", 240.0, 15),
        ("Ciprofloxacin Eye Drops", "Ciprofloxacin", "CIPDRP", "Topicals", "MediCorp", "bottle", 180.0, 20),
        ("Antiseptic Solution 100ml", "Povidone-Iodine", "AST100", "Topicals", "Acme Pharma", "bottle", 320.0, 18),
        ("Calamine Lotion 100ml", "Calamine", "CAL100", "Topicals", "BioCare", "bottle", 210.0, 20),
        ("Surgical Mask (50)", "—", "MSK050", "Devices", "MediCorp", "box", 850.0, 8),
        ("Digital Thermometer", "—", "THM001", "Devices", "MediCorp", "unit", 1200.0, 5),
        ("Blood Pressure Monitor", "—", "BPM001", "Devices", "HealPlus", "unit", 6800.0, 3),
        ("Glucometer Strips (25)", "—", "GLS025", "Devices", "HealPlus", "box", 1450.0, 6),
    ]
    meds_docs = []
    for name, generic, sku, cat_name, mfg, unit, price, reorder in meds_def:
        meds_docs.append({
            "name": name, "generic_name": generic, "sku": sku,
            "category_id": cat_ids[cat_name], "manufacturer": mfg,
            "unit": unit, "price": price, "reorder_level": reorder,
            "description": "", "created_at": now,
        })
    med_res = await db.medicines.insert_many(meds_docs)
    med_ids = list(med_res.inserted_ids)

    # Stock per branch — vary quantities and expiry to light up dashboard widgets
    stock_rows: list[dict] = []
    transactions: list[dict] = []
    for branch_idx, branch_id in enumerate([main_branch_id, kandy_branch_id]):
        for i, med_id in enumerate(med_ids):
            base_qty = [400, 35, 220, 180, 320, 25, 60, 80, 200, 40,
                        18, 90, 50, 65, 45, 75, 30, 12, 7, 22][i]
            qty = max(0, base_qty - (10 * branch_idx))
            # Make a few low / near-expiry on the Kandy branch and a few on Main
            days_to_expiry = [
                720, 540, 25, 400, 600, 380, 90, 200, 18, 500,
                160, 60, 800, 12, 270, 360, 900, 1000, 700, 80,
            ][i] - (15 * branch_idx)
            expiry = (now + timedelta(days=days_to_expiry)).date().isoformat()
            cost = round(meds_docs[i]["price"] * 0.75, 2)
            stock_rows.append({
                "medicine_id": med_id,
                "branch_id": branch_id,
                "batch_no": f"B{branch_idx+1}-{1000+i:04d}",
                "expiry_date": expiry,
                "quantity": qty,
                "cost_price": cost,
                "supplier_id": sup_ids[i % len(sup_ids)],
                "received_at": now,
            })
            transactions.append({
                "type": "in",
                "medicine_id": med_id,
                "branch_id": branch_id,
                "batch_no": f"B{branch_idx+1}-{1000+i:04d}",
                "quantity": qty,
                "user_id": None,
                "related_branch_id": None,
                "note": "Initial stock (seed)",
                "created_at": now,
            })

    if stock_rows:
        await db.stocks.insert_many(stock_rows)
    if transactions:
        await db.transactions.insert_many(transactions)

    log.warning(
        "Seed complete. Default admin: %s / %s — CHANGE THIS in production.",
        settings.admin_email, settings.admin_password,
    )
