import logging
from datetime import UTC, datetime, timedelta

from motor.motor_asyncio import AsyncIOMotorDatabase

from .config import settings
from .security import hash_password

log = logging.getLogger("uvicorn.error")


CFC_BRANCHES = [
    {"name": "Akuregoda (Keells Supermarket)", "district": "Colombo"},
    {"name": "Arangala (Keells Supermarket)", "district": "Colombo"},
    {"name": "Athurugiriya (Keells Supermarket)", "district": "Colombo"},
    {"name": "Attidiya (Keells Supermarket)", "district": "Colombo"},
    {"name": "Battaramulla (Keells Supermarket)", "district": "Colombo"},
    {"name": "Baddegana (Keells Supermarket)", "district": "Colombo"},
    {"name": "Crescat (Keells Supermarket)", "district": "Colombo"},
    {"name": "Duplication (Keells Supermarket)", "district": "Colombo"},
    {"name": "Embuldeniya (Keells Supermarket)", "district": "Colombo"},
    {"name": "Galle (Keells Supermarket)", "district": "Galle"},
    {"name": "Ganemulla (Keells Supermarket)", "district": "Gampaha"},
    {"name": "Godagama (Keells Supermarket)", "district": "Colombo"},
    {"name": "Godakawela (CFC Healthcare Premium Pharmacy)", "district": "Ratnapura"},
    {"name": "Gorakana (Keells Supermarket)", "district": "Kalutara"},
    {"name": "Hokandara (Keells Supermarket)", "district": "Colombo"},
    {"name": "Jaffna (Keells Supermarket)", "district": "Jaffna"},
    {"name": "Kadawatha (Keells Supermarket)", "district": "Gampaha"},
    {"name": "Kaduwela (Keells Supermarket)", "district": "Colombo"},
    {"name": "Kaluthara (Keells Supermarket)", "district": "Kalutara"},
    {"name": "Kelaniya (Keells Supermarket)", "district": "Gampaha"},
    {"name": "Kesbewa (Keells Supermarket)", "district": "Colombo"},
    {"name": "Kiribathgoda (Keells Supermarket)", "district": "Gampaha"},
    {"name": "Kochchikade (Keells Supermarket)", "district": "Gampaha"},
    {"name": "Kotahena (Keells Supermarket)", "district": "Colombo"},
    {"name": "Kottawa 2 (Keells Supermarket)", "district": "Colombo"},
    {"name": "Kurunegala (Keells Supermarket)", "district": "Kurunegala"},
    {"name": "Kurana (Keells Supermarket)", "district": "Gampaha"},
    {"name": "Maharagama Mega Pharmacy", "district": "Colombo"},
    {"name": "Makola (Keells Supermarket)", "district": "Gampaha"},
    {"name": "Mathugama (Keells Supermarket)", "district": "Kalutara"},
    {"name": "Minuwangoda (Keells Supermarket)", "district": "Gampaha"},
    {"name": "Nalluruwa (Keells Supermarket)", "district": "Kalutara"},
    {"name": "Nugegoda (Keells Supermarket)", "district": "Colombo"},
    {"name": "Pallekele (Keells Supermarket)", "district": "Kandy"},
    {"name": "Panadura (Keells Supermarket)", "district": "Kalutara"},
    {"name": "Piliyandala (Keells Supermarket)", "district": "Colombo"},
    {"name": "Athurugiriya (CFC Healthcare Premium Pharmacy)", "district": "Colombo"},
    {"name": "Attidiya (CFC Healthcare Premium Pharmacy)", "district": "Colombo"},
    {"name": "Ethulkotte (CFC Healthcare Premium Pharmacy)", "district": "Colombo"},
    {"name": "Kandy (CFC Healthcare Premium Pharmacy)", "district": "Kandy"},
    {"name": "Koswatta (CFC Healthcare Premium Pharmacy)", "district": "Colombo"},
    {"name": "Kottawa (CFC Healthcare Premium Pharmacy)", "district": "Colombo"},
    {"name": "Mirihana (CFC Healthcare Premium Pharmacy)", "district": "Colombo"},
    {"name": "Pelmadulla (CFC Healthcare Premium Pharmacy)", "district": "Ratnapura"},
    {"name": "Piliyandala (CFC Healthcare Premium Pharmacy)", "district": "Colombo"},
    {"name": "Rathnapura (CFC Healthcare Premium Pharmacy)", "district": "Ratnapura"},
    {"name": "Ragama (Keells Supermarket)", "district": "Gampaha"},
    {"name": "Rathnapura 1 (Keells Supermarket)", "district": "Ratnapura"},
    {"name": "Rathnapura 2 (Keells Supermarket)", "district": "Ratnapura"},
    {"name": "Seeduwa (Keells Supermarket)", "district": "Gampaha"},
    {"name": "Sri Jayawardhanapura (CFC Healthcare Premium Pharmacy)", "district": "Colombo"},
    {"name": "Thalawathugoda (Keells Supermarket)", "district": "Colombo"},
    {"name": "Wattala (Keells Supermarket)", "district": "Gampaha"},
    {"name": "Yakkala (Keells Supermarket)", "district": "Gampaha"},
]


def _branch_meta(name: str) -> tuple[str, str, list[str]]:
    """(branch_type, opening_hours, services) — demo placeholders by outlet
    type until CFC supplies per-branch data (Phase 1 client dependency)."""
    if "Mega Pharmacy" in name:
        return (
            "mega",
            "Open 24 hours, 7 days",
            ["Prescription dispensing", "OTC medicines", "Pharmacist consultation",
             "Blood pressure check", "Home delivery dispatch"],
        )
    if "Premium" in name:
        return (
            "premium",
            "8:00 AM – 10:00 PM daily",
            ["Prescription dispensing", "OTC medicines", "Pharmacist consultation",
             "Blood pressure check"],
        )
    return (
        "supermarket",
        "9:00 AM – 10:00 PM daily (follows Keells store hours)",
        ["Prescription dispensing", "OTC medicines"],
    )


async def downgrade_agent_account(db: AsyncIOMotorDatabase) -> None:
    """Databases seeded before the agent role gave the chat agent account the
    admin role. Move that one account (AGENT_EMAIL) to the agent role. A voice
    agent account made by hand on the Users page is changed there."""
    res = await db.users.update_one(
        {"email": settings.agent_email, "role": "admin"}, {"$set": {"role": "agent"}}
    )
    if res.modified_count:
        log.info("Changed %s from the admin role to the agent role", settings.agent_email)


async def seed_if_empty(db: AsyncIOMotorDatabase) -> None:
    if await db.users.count_documents({}) > 0:
        return

    log.info("Seeding initial CFC Pharmacy data (first run)...")

    now = datetime.now(UTC)

    # Branches
    branch_docs = []
    for b in CFC_BRANCHES:
        btype, hours, services = _branch_meta(b["name"])
        branch_docs.append({
            "name": b["name"],
            "district": b["district"],
            "address": f"{b['name']}, {b['district']}",
            "phone": "",
            "manager_name": "",
            "is_active": True,
            "branch_type": btype,
            "opening_hours": hours,
            "services": services,
            "created_at": now,
        })
    br_res = await db.branches.insert_many(branch_docs)
    branch_ids = list(br_res.inserted_ids)
    by_name = {doc["name"]: bid for doc, bid in zip(branch_docs, branch_ids)}

    # Users — admin + two flagship pharmacists
    users = [
        {"email": settings.admin_email, "password_hash": hash_password(settings.admin_password),
         "full_name": "System Administrator", "role": "admin", "branch_id": None,
         "is_active": True, "created_at": now},
        # Service account used by the chat AI agent. The "agent" role can call
        # only the agent API (least privilege, deps.require_agent).
        {"email": settings.agent_email, "password_hash": hash_password(settings.agent_password),
         "full_name": "Chat AI Agent (service account)", "role": "agent", "branch_id": None,
         "is_active": True, "created_at": now},
        {"email": "maharagama@cfcpharmacy.local",
         "password_hash": hash_password(settings.pharmacist_password),
         "full_name": "Maharagama Pharmacist", "role": "pharmacist",
         "branch_id": by_name["Maharagama Mega Pharmacy"],
         "is_active": True, "created_at": now},
        {"email": "kandy@cfcpharmacy.local",
         "password_hash": hash_password(settings.pharmacist_password),
         "full_name": "Kandy Pharmacist", "role": "pharmacist",
         "branch_id": by_name["Kandy (CFC Healthcare Premium Pharmacy)"],
         "is_active": True, "created_at": now},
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

    # Medicines — final bool is `is_otc`: orderable in chat without a
    # prescription. Rx-only items flow through the pharmacist-reviewed
    # prescription workflow instead.
    meds_def = [
        ("Paracetamol 500mg", "Paracetamol", "PCM500", "Tablets", "Acme Pharma", "tablet", 5.0, 100, True),
        ("Amoxicillin 250mg", "Amoxicillin", "AMX250", "Tablets", "Acme Pharma", "capsule", 12.0, 50, False),
        ("Ibuprofen 400mg", "Ibuprofen", "IBU400", "Tablets", "BioCare", "tablet", 8.0, 80, True),
        ("Cetirizine 10mg", "Cetirizine", "CET010", "Tablets", "BioCare", "tablet", 4.0, 60, True),
        ("Metformin 500mg", "Metformin", "MET500", "Tablets", "Acme Pharma", "tablet", 6.0, 100, False),
        ("Atorvastatin 10mg", "Atorvastatin", "ATV010", "Tablets", "HealPlus", "tablet", 15.0, 40, False),
        ("Cough Syrup 100ml", "Dextromethorphan", "CGH100", "Syrups", "BioCare", "bottle", 220.0, 20, True),
        ("Paracetamol Syrup 60ml", "Paracetamol", "PCMSYR", "Syrups", "Acme Pharma", "bottle", 180.0, 25, True),
        ("ORS Sachet", "Oral Rehydration Salts", "ORS001", "Syrups", "HealPlus", "sachet", 45.0, 50, True),
        ("Vitamin B Complex Syrup", "Vit B Complex", "VBC100", "Syrups", "BioCare", "bottle", 320.0, 15, True),
        ("Insulin Regular 10ml", "Insulin", "INS010", "Injections", "MediCorp", "vial", 1400.0, 10, False),
        ("Diclofenac 75mg Injection", "Diclofenac", "DIC075", "Injections", "HealPlus", "ampoule", 55.0, 25, False),
        ("Hydrocortisone 1% Cream", "Hydrocortisone", "HC1CRM", "Topicals", "BioCare", "tube", 240.0, 15, True),
        ("Ciprofloxacin Eye Drops", "Ciprofloxacin", "CIPDRP", "Topicals", "MediCorp", "bottle", 180.0, 20, False),
        ("Antiseptic Solution 100ml", "Povidone-Iodine", "AST100", "Topicals", "Acme Pharma", "bottle", 320.0, 18, True),
        ("Calamine Lotion 100ml", "Calamine", "CAL100", "Topicals", "BioCare", "bottle", 210.0, 20, True),
        ("Surgical Mask (50)", "—", "MSK050", "Devices", "MediCorp", "box", 850.0, 8, True),
        ("Digital Thermometer", "—", "THM001", "Devices", "MediCorp", "unit", 1200.0, 5, True),
        ("Blood Pressure Monitor", "—", "BPM001", "Devices", "HealPlus", "unit", 6800.0, 3, True),
        ("Glucometer Strips (25)", "—", "GLS025", "Devices", "HealPlus", "box", 1450.0, 6, True),
    ]
    meds_docs = []
    for name, generic, sku, cat_name, mfg, unit, price, reorder, is_otc in meds_def:
        meds_docs.append({
            "name": name, "generic_name": generic, "sku": sku,
            "category_id": cat_ids[cat_name], "manufacturer": mfg,
            "unit": unit, "price": price, "reorder_level": reorder,
            "is_otc": is_otc,
            "description": "", "created_at": now,
        })
    med_res = await db.medicines.insert_many(meds_docs)
    med_ids = list(med_res.inserted_ids)

    # Per-branch stock — partial coverage (~60% of medicines per branch),
    # with deterministic low-stock and near-expiry sprinkles for dashboard widgets.
    stock_rows: list[dict] = []
    transactions: list[dict] = []
    for branch_idx, branch_id in enumerate(branch_ids):
        for med_idx, med_id in enumerate(med_ids):
            seed = branch_idx * 31 + med_idx * 17
            # Skip ~40% of (branch, medicine) pairs for realistic gaps.
            if seed % 5 in (0, 1):
                continue

            reorder = meds_docs[med_idx]["reorder_level"]
            if seed % 12 == 0:
                qty = max(0, reorder - (seed % (reorder + 1)))
            else:
                qty = reorder * 3 + (seed % 80) + 10

            days = 15 + (seed % 35) if seed % 13 == 0 else 90 + ((seed * 7) % 750)
            expiry = (now + timedelta(days=days)).date().isoformat()
            cost = round(meds_docs[med_idx]["price"] * 0.75, 2)
            batch_no = f"B{branch_idx+1:02d}-{1000+med_idx:04d}"

            stock_rows.append({
                "medicine_id": med_id,
                "branch_id": branch_id,
                "batch_no": batch_no,
                "expiry_date": expiry,
                "quantity": qty,
                "cost_price": cost,
                "supplier_id": sup_ids[seed % len(sup_ids)],
                "received_at": now,
            })
            transactions.append({
                "type": "in",
                "medicine_id": med_id,
                "branch_id": branch_id,
                "batch_no": batch_no,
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
