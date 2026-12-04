# Agent API (chat and voice AI agents)

These endpoints serve two existing AI agents: the CFC Pharmacy chat AI agent (WhatsApp through Chatwoot) and the CFC Pharmacy voice AI agent (phone calls in English and Sinhala through a SIP trunk and LiveKit). Both call the same APIs as function tools (SRS FR-049 to FR-074).

## Voice AI agent notes

- The voice agent logs in with its own service account (SRS FR-071). An admin creates it on the Users page with the **AI agent** (`agent`) role, separate from the chat agent account. Disable one account to stop one agent without the other.
- It uses `check_availability`, `find_branch`, `place_order`, `check_order_status` and `log_feedback`. A caller cannot send a photo, so prescriptions stay on WhatsApp.
- It sends the caller ID of the call as `phone` (SRS FR-073), never a number the caller says.
- Store the LiveKit call id in `conversation_id` (SRS FR-070).
- Error `detail` strings and notes stay at most two short sentences so the agent can read them out (SRS FR-074).

## Read-only endpoints

Read-only endpoints designed for an external chat or voice AI agent. Given a natural-language question like *"Do you have Panadol at the Kandy branch?"*, the agent extracts a medicine fragment and an optional branch fragment, makes one call, and renders the answer.

All endpoints are mounted under `/api/agent`. They reuse the existing bearer-JWT auth and require the `agent` role (admins may also call them to test). They do not scope by branch, so the agent sees every branch.

An `agent` account can call only the agent tools: `GET /api/agent/*`, `POST /api/orders/agent`, `POST /api/prescriptions`, `POST /api/prescriptions/{reference}/confirm`, `POST /api/feedback` and `GET /api/auth/me`. Every other API returns 403 for it, so a leaked agent token cannot change stock or users (SRS NFR-011, ISD-024). It also cannot sign in to the web app.

## Authentication

Same as the rest of the API: log in once, attach the token to each request.

```bash
TOKEN=$(curl -s http://localhost/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@pharmacy.local","password":"admin123"}' \
  | jq -r .access_token)

curl -H "Authorization: Bearer $TOKEN" http://localhost/api/agent/availability?q=panadol
```

Tokens expire after `JWT_EXPIRE_MINUTES` (default 720, i.e. 12 hours). For a long-running agent, either re-login on 401 or raise that value via `.env`.

> **Service account (Phase 1):** the seed now creates a dedicated chat-agent identity — `AGENT_EMAIL` / `AGENT_PASSWORD` in `.env` (default `agent@pharmacy.local` / `agent123`), `agent` role. A database seeded before the agent role had this account as admin: the API moves it to the `agent` role at start. The agent should log in with this account, not the human admin login, so its secret rotates independently and its activity is distinguishable.

---

## `GET /api/agent/availability`

The main endpoint. Resolves a medicine query against the catalog, optionally restricts to one or more branches matched by id or by name/district fragment, and returns per-branch aggregated quantities and nearest expiry.

### Query parameters

| Name              | Type    | Default | Notes                                                                                                  |
| ----------------- | ------- | ------- | ------------------------------------------------------------------------------------------------------ |
| `q`               | string  | —       | Medicine name, generic name, or SKU fragment. Case-insensitive substring. Optional if `branch` is set. |
| `branch`          | string  | —       | A branch ObjectId, or a fragment of branch name or district. Optional if `q` is set.                   |
| `include_expired` | boolean | `false` | When `false`, batches with `expiry_date <= today` are skipped.                                         |
| `limit`           | int     | `10`    | Max medicines returned (1–50).                                                                         |
| `offset`          | int     | `0`     | Skip this many medicines — pair with `limit` to page through long results.                             |

At least one of `q` or `branch` must be provided. If only `branch` is set, the response lists the medicines with the largest quantities at that branch (capped by `limit`, offset by `offset`).

### Response shape

```json
{
  "query": { "medicine": "panadol", "branch": "kandy", "include_expired": false },
  "branches_searched": [
    { "id": "65f...", "name": "Kandy (CFC Healthcare Premium Pharmacy)", "district": "Kandy" }
  ],
  "matches": [
    {
      "medicine": {
        "id": "65f...",
        "name": "Paracetamol 500mg",
        "generic_name": "Paracetamol",
        "sku": "PCM500",
        "manufacturer": "Acme Pharma",
        "unit": "tablet",
        "price": 5.0,
        "reorder_level": 100
      },
      "summary": {
        "total_quantity": 320,
        "branch_count": 1,
        "in_stock": true
      },
      "branches": [
        {
          "branch_id": "65f...",
          "branch_name": "Kandy (CFC Healthcare Premium Pharmacy)",
          "district": "Kandy",
          "quantity": 320,
          "batches_count": 3,
          "nearest_expiry": "2026-08-15",
          "below_reorder": false
        }
      ]
    }
  ],
  "pagination": {
    "offset": 0,
    "limit": 10,
    "returned": 1,
    "total": 1,
    "has_more": false
  }
}
```

`pagination.total` is the total number of medicines that match the query (or, in branch-only mode, the total number of medicines with stock at that branch). `has_more` is `true` when the agent should fetch the next page with `offset = offset + returned`.

Empty-result responses include a `note` describing whether the medicine, the branch, or both failed to resolve. `branches` inside a match may be empty if the medicine exists in the catalog but is unstocked at the requested branch(es).

### Examples

The agent can map most user utterances to one of these patterns.

```bash
# "Do you have Paracetamol?"   → cross-branch availability
curl -H "Authorization: Bearer $TOKEN" \
  'http://localhost/api/agent/availability?q=paracetamol'

# "Is Amoxicillin available at Kandy?"   → name + branch fuzzy
curl -H "Authorization: Bearer $TOKEN" \
  'http://localhost/api/agent/availability?q=amoxicillin&branch=kandy'

# "Which Keells pharmacy has Ibuprofen?"   → many branches match
curl -H "Authorization: Bearer $TOKEN" \
  'http://localhost/api/agent/availability?q=ibuprofen&branch=Keells'

# "What's most stocked at Maharagama?"   → branch only, no q
curl -H "Authorization: Bearer $TOKEN" \
  'http://localhost/api/agent/availability?branch=Maharagama&limit=20'

# "Show me what's left, including expired batches"
curl -H "Authorization: Bearer $TOKEN" \
  'http://localhost/api/agent/availability?q=insulin&include_expired=true'
```

### Behaviour notes

- Medicine search is a case-insensitive regex against `name`, `generic_name`, and `sku`. The query is regex-escaped server-side so special characters in user input are safe.
- **Typo tolerance:** when the substring match finds nothing, the endpoint falls back to fuzzy similarity (difflib, threshold 0.72, scored against full names, generic names, and their individual words). Fuzzy responses set `query.match_type` to `"fuzzy"` (vs `"exact"`) and include a `note` telling the agent to confirm the intended medicine with the user before stating availability. A query that fails both passes returns the usual empty-result shape.
- Branch search splits the query on whitespace and requires *every* token to appear (case-insensitively) in `name` or `district` — order-agnostic, so `"Premium Kandy"` resolves the same row as `"Kandy Premium"` or `"Kandy CFC Premium"`. An exact ObjectId is also accepted and bypasses the token match.
- Quantities are summed across all batches; `nearest_expiry` is the soonest expiry among them (the next batch the pharmacy will lose).
- `below_reorder` compares the per-branch aggregated quantity against the catalog's `reorder_level` and is useful for warning the user when a medicine is technically in stock but about to run out.
- Branches in each match are sorted by quantity descending — the agent can read the first entry as "best place to get this".

---

## `GET /api/agent/branches`

Lean branch list intended for the agent to disambiguate user-uttered branch names ("the Kandy one", "any Keells branch in Gampaha").

### Query parameters

| Name | Type   | Default | Notes                                |
| ---- | ------ | ------- | ------------------------------------ |
| `q`  | string | —       | Fragment of branch name or district. |

### Response shape

```json
[
  {
    "id": "65f...",
    "name": "Kandy (CFC Healthcare Premium Pharmacy)",
    "district": "Kandy",
    "is_active": true,
    "branch_type": "premium",
    "opening_hours": "8:00 AM – 10:00 PM daily",
    "services": ["Prescription dispensing", "OTC medicines", "Pharmacist consultation", "Blood pressure check"],
    "phone": "",
    "address": "Kandy (CFC Healthcare Premium Pharmacy), Kandy"
  }
]
```

`branch_type` is one of `mega` / `premium` / `supermarket`; `opening_hours` and `services` are seeded placeholders per outlet type until CFC supplies per-branch data. `GET /api/branches` returns the same data with the full doc shape; this variant is just trimmed and supports `q` for convenience.

---

## `POST /api/feedback`

Customer feedback / complaint tickets (Phase 1). Any authenticated account may create, agent accounts included (the chat agent uses its service account); listing (`GET /api/feedback`, filterable by `status` / `category`) and status changes (`PATCH /api/feedback/{id}`) are admin-only, surfaced in the SPA under **Admin → Feedback**.

```bash
curl -X POST -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  http://localhost:8083/api/feedback -d '{
    "category": "quality_issue",
    "message": "Customer reports expired Paracetamol syrup bought at Kandy on 8 June.",
    "customer_name": "Nimal",
    "branch": "Kandy (CFC Healthcare Premium Pharmacy)",
    "conversation_id": "1234",
    "source": "chat"
  }'
```

Response includes a human-friendly `reference` (sequential, e.g. `"FB-00042"`) plus `status: "open"` — the agent quotes the reference back to the customer. `category` ∈ `complaint | feedback | suggestion | quality_issue | other`; `status` ∈ `open | in_progress | resolved`.

---

## Phase 2 — prescriptions, orders & reservations

All references are sequential and prefix-typed: `RX-` prescriptions, `OD-` orders, `RS-` reservations. Validation errors (400/409) carry a human-readable `detail` written for the agent to relay to the customer (ambiguous names list candidates, the OTC gate points to the prescription flow, etc.).

### `POST /api/prescriptions` (agent)

Prescription photo intake. Body: `customer_phone`, `customer_name`, `branch` (name fragment — must resolve to exactly one), `image_base64` (≤ 8 MB decoded), `image_mime`, `conversation_id`, `notes`, and `consent` which **must be true** (the agent captures storage consent in chat first). The image is encrypted at rest and auto-purged after `PRESCRIPTION_RETENTION_DAYS` (default 180); the record survives. Status flow: `received → in_review → quoted → approved | rejected | cancelled` — pharmacists drive it from the SPA's **Prescriptions** console, where every quote/approval is recorded under their login.

### `POST /api/prescriptions/{reference}/confirm` (agent)

Relays the customer's decision on a quote: `{"accept": true|false, "customer_phone": "..."}` (phone must match the prescription). Accept → creates the `rx` order (response includes it) carrying `approved_by` = the quoting pharmacist; decline → prescription `cancelled`.

### `POST /api/orders/agent` (agent)

Creates an `otc` order or a `reservation`:

```json
{
  "order_type": "otc",
  "customer_phone": "+9477...",
  "customer_name": "Nimal",
  "branch": "kandy premium",
  "items": [{"medicine": "Paracetamol 500mg", "quantity": 2}],
  "conversation_id": "1234"
}
```

Enforced server-side: ≤ 5 lines, ≤ 10 units each; branch and each medicine must resolve to exactly one match; `otc` orders reject non-`is_otc` items; availability is pre-checked per line. Reservations start `held` with `hold_expires_at` = +24 h and flag `requires_prescription_at_pickup` when they contain Rx items. Status machine (`pending → confirmed → ready → completed`, reservations `held → collected | expired`, both cancellable) is driven from the SPA's **Orders** page; completing deducts stock FEFO with audit rows.

### `GET /api/agent/orders?phone=&reference=`

Chat-lean status lookup. `phone` is required and must match the records (a customer can never read another's). Without `reference`: the customer's 10 most recent orders/reservations + 5 prescriptions. With an `OD-`/`RS-`/`RX-` reference: just that record. Quoted prescriptions embed the full pharmacist quote (items, prices, total, note, `quoted_by_name`) so the agent can present it for confirmation.

### Catalogue flag

Medicines now carry `is_otc` (also returned inside `/api/agent/availability` matches). `false` = prescription-only: not orderable via `otc` orders, reservable only with the pickup-prescription flag.

---

## Supporting endpoints already in the API

These were not built for the agent specifically but are useful and live behind the same JWT.

| Endpoint                  | Purpose                                                                            |
| ------------------------- | ---------------------------------------------------------------------------------- |
| `GET /api/medicines?q=`   | Search the catalog. Useful if the agent only wants to know *if* a medicine exists. |
| `GET /api/branches`       | Full branch documents (address, phone, manager).                                   |
| `GET /api/stock/low`      | Per-medicine/branch rows currently at or below reorder level.                      |
| `GET /api/stock/expiring` | Batches expiring within `days` (default 30).                                       |
| `GET /api/health`         | Liveness probe (no auth).                                                          |

---

## Suggested agent prompt skeleton

```
You are a pharmacy stock assistant for the CFC Pharmacy network. To answer
availability questions, call GET /api/agent/availability with:
  - q     = the medicine the user named (use the most distinctive fragment)
  - branch= the branch or district they mentioned (omit for a network-wide answer)

When the response has matches, respond with: medicine name, total quantity,
which branches stock it (sorted by quantity), and warn if `below_reorder` or
`nearest_expiry` is within 30 days. When matches is empty, say so and offer
to search by generic name instead.
```
