# Chat Agent API

Read-only endpoints designed for an external chat AI agent. Given a natural-language question like *"Do you have Panadol at the Kandy branch?"*, the agent extracts a medicine fragment and an optional branch fragment, makes one call, and renders the answer.

All endpoints are mounted under `/api/agent`. They reuse the existing bearer-JWT auth and require the `admin` role so the agent can see every branch.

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

> **Recommendation if you productionise this:** add a dedicated service account (admin role, password rotated out of band) rather than reusing the human admin login.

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
  { "id": "65f...", "name": "Kandy (CFC Healthcare Premium Pharmacy)", "district": "Kandy", "is_active": true },
  { "id": "65f...", "name": "Pallekele (Keells Supermarket)",          "district": "Kandy", "is_active": true }
]
```

`GET /api/branches` returns the same data with the full doc shape; this variant is just trimmed and supports `q` for convenience.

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
