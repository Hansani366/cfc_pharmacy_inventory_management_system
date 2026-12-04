# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

> **Naming:** as of Phase 2 this is the **CFC Pharmacy Operations Platform** (the repo/deploy names still say "Inventory_Management_System"/IMS). Inventory remains one module; customers, prescriptions, orders/reservations and feedback sit alongside it behind the same auth, audit and Agent-API patterns.

## Common commands

The project is designed to run as a Docker Compose stack — there is no local Python venv or root-level package manifest.

```bash
# First-time setup: copy env, then build & start
cp .env.example .env
docker compose up --build

# Iterate on backend code (no auto-reload in the container)
docker compose restart backend

# Reset everything (also drops the mongo volume → triggers re-seed on next start)
docker compose down -v && docker compose up --build

# Frontend dev server (Vite on :5173) — backend must be reachable; set VITE_API_BASE if not behind nginx
cd frontend && npm install && npm run dev
cd frontend && npm run build         # produces dist/ that nginx serves in the prod image
```

The frontend container publishes on **host port 8083** (not 80) — the host's system nginx reverse-proxies `cfc-ims.cyberone.lk` → `127.0.0.1:8083`. So locally the app is at `http://localhost:8083`, and curl/health checks should target that port.

There is no test suite or formatter configured in this repo — don't invent commands for those. The linter is `ruff check` through the pre-commit hooks (see Code checks below). (The `test` stage in [.gitlab-ci.yml](.gitlab-ci.yml) is a stub — it `echo`s a fake 90% coverage; there is nothing to actually run.) Smoke-test by hitting `GET /api/health` and logging in via the seeded credentials in [readme.md](readme.md).

### Deployment (GitLab CI)
[.gitlab-ci.yml](.gitlab-ci.yml) runs `test → build → deploy`. These jobs skip the weekly Dependabot schedule. Build/deploy run only on the default branch (`main`) and skip `dependabot*` branches, so only merged code is built and deployed; other branch pushes run the test stage only. **build** builds and pushes two images (`cfc_ims-backend` from `./backend`, `cfc_ims-frontend` from `./frontend`) to the Harbor registry, tagged with the short commit SHA. **deploy** SSHes to the remote host and pulls/restarts the stack in `/opt/cfc-ims` (kept separate from the co-located `/opt/chat-ai-agents`). Registry/SSH creds come from masked CI variables, not the repo.

## Code checks

- Pre-commit hooks run on every commit: file hygiene, gitleaks (secrets) and `ruff check` (`ruff.toml`). Run them all with `uvx pre-commit run --all-files`. Do not skip them with `--no-verify`.
- Dependabot: `.github/dependabot.yml` for GitHub and `.gitlab/dependabot.yml` with `.gitlab/dependabot-ci.yml` for GitLab (dependabot-gitlab, weekly pipeline schedule with `DEPENDABOT=true`). Keep both config files in step.

## Architecture

### Request path
Browser → nginx (`frontend` container, host :8083 → container :80) → FastAPI (`backend` container, port 8000) → MongoDB. nginx serves the built SPA at `/` and reverse-proxies `/api/*` to the backend (see [frontend/nginx.conf](frontend/nginx.conf)). Same-origin in prod, so the wide-open CORS in [backend/app/main.py](backend/app/main.py) is for dev convenience only.

### Backend (FastAPI + Motor, no ORM)
- **Stored documents are plain dicts, not Pydantic models.** Pydantic schemas in [backend/app/schemas.py](backend/app/schemas.py) validate request bodies only. Responses go through `doc_out` / `docs_out` ([backend/app/models.py](backend/app/models.py)), which stringifies ObjectIds, ISO-formats datetimes, and **strips `password_hash`** — always return through these helpers, never raw Motor documents.
- **ObjectId conversion is centralized** in `to_object_id` ([backend/app/models.py:13](backend/app/models.py#L13)). It returns `None` for invalid input rather than raising; callers must check and return 400/404 themselves. Routers consistently use this pattern.
- **Indexes are ensured at startup** in `_ensure_indexes` ([backend/app/database.py:34](backend/app/database.py#L34)). Uniqueness is enforced on `users.email`, `branches.name`, `categories.name`, `medicines.sku`, and the `(medicine_id, branch_id, batch_no)` triple on `stocks` — that triple is the natural key for a stock row.
- **Seeding only runs when the `users` collection is empty** ([backend/app/seed.py](backend/app/seed.py), called from `main.lifespan`). Adding/changing seed data after first boot requires `docker compose down -v`.
- **Email validation is deliberately permissive** ([backend/app/schemas.py:7](backend/app/schemas.py#L7)) so that `.local` TLDs used by seeded accounts (e.g. `admin@pharmacy.local`) pass — don't swap in `EmailStr`.

### Auth & branch scoping (read before touching any router)
JWT bearer tokens; three roles: `admin`, `pharmacist` and `agent` (the AI agent service accounts). **Deny by default for agents:** `get_current_user` (staff) and `require_admin` refuse the `agent` role; only `require_agent` (agent or admin) and `get_any_user` let it in, and only the seven agent tool routes plus `GET /api/auth/me` use them. A new route that an agent must call has to opt in explicitly. Never switch a staff route to `get_any_user`. The critical helper is `scope_branch(requested, user)` in [backend/app/deps.py:57](backend/app/deps.py#L57):
- **Admin** can request any `branch_id`, and `None` means "all branches".
- **Pharmacist** is forced to their own `branch_id`; any mismatch returns 403.

Every router that accepts a `branch_id` query/body must route it through `scope_branch`. Transfers have an extra constraint — pharmacists can only transfer *out of* their own branch ([backend/app/routers/transfers.py:30](backend/app/routers/transfers.py#L30)).

### Stock domain model
- A `stocks` row is a per-batch lot at a specific branch: `(medicine_id, branch_id, batch_no)` is unique, with `quantity`, `expiry_date`, `cost_price`, `supplier_id`.
- All mutations go through atomic `find_one_and_update` with a `quantity: {$gte: …}` guard so we can't oversell ([backend/app/routers/stock.py](backend/app/routers/stock.py), [backend/app/routers/transfers.py](backend/app/routers/transfers.py)). Don't introduce read-then-write patterns here.
- Every mutation also writes to `transactions` (the audit log). Transfers write **two** rows — `transfer_out` at the source and `transfer_in` at the destination — linked by `related_branch_id`.
- The "low stock" endpoint is an aggregation that compares per-batch sums against `medicines.reorder_level` ([backend/app/routers/stock.py:152](backend/app/routers/stock.py#L152)); "expiring" filters on `expiry_date <= today+days`.
- Routers eagerly join medicine/branch/supplier names via an `_enrich` step so the SPA doesn't N+1.
- `GET /api/dashboard` ([backend/app/routers/dashboard.py](backend/app/routers/dashboard.py)) returns branch-scoped summary counts/aggregates for the SPA home — it routes `branch_id` through `scope_branch` like every other branch-aware endpoint.

### Agent API (`/api/agent`)
Read-only endpoints designed for the external chat AI agent and voice AI agent (both existed before this system; the SRS makes these APIs a Must) — see [AGENT_API.md](AGENT_API.md) for the full contract. Key points to preserve when editing [backend/app/routers/agent.py](backend/app/routers/agent.py):
- **`require_agent`** (role `agent`, or `admin` for testing). These routes do not use `scope_branch`, so the agent sees every branch without the admin role (SRS NFR-011, ISD-024). The agent logs in with the seeded **service account** (`AGENT_EMAIL`/`AGENT_PASSWORD`, default `agent@pharmacy.local`, role `agent`), not the human admin. `seed.downgrade_agent_account` moves an older admin-role `AGENT_EMAIL` account to `agent` at start. The web app refuses to sign in an agent account.
- Medicine search regex-escapes the user query before substring-matching `name`/`generic_name`/`sku` — keep that escape in place. When the substring pass finds nothing, `_fuzzy_resolve_medicines` falls back to difflib similarity (threshold 0.72 against names, generic names, and their words) and flags the response `query.match_type: "fuzzy"` + a cautionary `note` — the chat agent relies on that flag to present results as "did you mean…?", so don't drop it.
- Branch resolver splits on whitespace and requires *every* token to appear in `name` or `district` (order-agnostic), or accepts a raw ObjectId. Don't regress this to a single-substring match.
- `/api/agent/branches` also returns `branch_type` / `opening_hours` / `services` (seeded placeholders by outlet type in [backend/app/seed.py](backend/app/seed.py)).
- Responses include a `pagination` block and aggregate per-branch quantity + `nearest_expiry` + `below_reorder` so the agent can answer "where is it / when does it run out / when does it expire" in one call.

### Phase 2 modules — customers, prescriptions, orders

- **Customers** ([backend/app/routers/customers.py](backend/app/routers/customers.py)) — profiles keyed by phone (the WhatsApp number, or the caller ID for the voice agent). `upsert_customer` is the single write path, called from prescription/order creation; consent flags (`prescription_storage`/`reminders`/`marketing`) default False, are OR-ed in on explicit grants, and are only revoked via the admin consent endpoint.
- **Prescriptions** ([backend/app/routers/prescriptions.py](backend/app/routers/prescriptions.py)) — status machine `received → in_review → quoted → approved | rejected | cancelled`, every transition `$push`ed to `history` with the acting user. Images live in `prescription_images`, **Fernet-encrypted** ([backend/app/crypto.py](backend/app/crypto.py), key = `PRESCRIPTION_ENC_KEY`) and auto-purged by a TTL index on `purge_at` (default 180 days) — the record is retained. `POST /{reference}/confirm` is how the chat agent relays the customer's accept/decline; accept creates an `rx` order via `create_order_record` carrying `approved_by` = the quoting pharmacist (the compliance gate: no Rx order without a named pharmacist).
- **Orders** ([backend/app/routers/orders.py](backend/app/routers/orders.py)) — one collection for `otc` / `rx` / `reservation` with a per-type transition map (`_TRANSITIONS`). The agent creation endpoint (`POST /api/orders/agent`) enforces: quantity caps from settings (5 lines × 10 units), exact-single-match branch and medicine resolution (ambiguity returns a 400 whose `detail` lists candidates — the chat agent relays it), the **OTC gate** (`is_otc` flag on medicines; Rx items rejected with a pointer to the prescription flow), and a non-expired availability pre-check. Marking `completed`/`collected` deducts stock **FEFO** (earliest expiry first) using the same atomic quantity-guard + `transactions` audit pattern as /api/stock.
- **Agent status lookup** — `GET /api/agent/orders?phone=&reference=` returns a chat-lean merge of the customer's orders, reservations and prescriptions; phone is mandatory and must match (no cross-customer reads). Quoted prescriptions embed the full quote so the agent can present it.
- 400/409 `detail` strings on these endpoints are **written for the chat agent to relay** — keep them human-readable and actionable when editing.

### Feedback tickets (`/api/feedback`)
Customer feedback/complaints captured by the chat agent ([backend/app/routers/feedback.py](backend/app/routers/feedback.py)). POST is open to any authenticated user and returns a sequential human-friendly `reference` (`FB-00042`, allocated via an atomic `$inc` on the `counters` collection); GET/PATCH are admin-only and back the SPA's **Admin → Feedback** triage page. `status` ∈ open/in_progress/resolved.

### Frontend (React 18 + Vite + Tailwind + React Router + axios + react-query)
- All routes except `/login` are wrapped in `ProtectedRoute` → `Layout`; the `branches` and `users` routes additionally require `adminOnly` ([frontend/src/App.jsx](frontend/src/App.jsx)).
- `AuthContext` holds `{ user, token, activeBranchId }`. The JWT and `activeBranchId` persist to `localStorage`. On login, pharmacists are pinned to their own branch; admins default to "all branches" (empty string) and can switch via the topbar. List/detail pages pass `activeBranchId` as a query parameter — keep that convention.
- The axios client ([frontend/src/api/client.js](frontend/src/api/client.js)) injects the bearer token and globally redirects to `/login` on any 401. Use `apiErrorMessage(err)` to extract FastAPI's `detail` (string or validation-error array) into a toast-friendly message.
- API base defaults to `/api` (same-origin via nginx). Override with `VITE_API_BASE` when running `npm run dev` against a backend on another host/port.

## Conventions worth preserving

- New routers go in `backend/app/routers/`, wired in [backend/app/main.py](backend/app/main.py) with prefix `/api/<name>`.
- Pass IDs as strings across the wire; convert with `to_object_id` at the edge and only store ObjectIds in Mongo.
- When a pharmacist endpoint accepts a `branch_id`, route it through `scope_branch` — do not re-implement the role check.
- Every `$regex` built from user text goes through `re.escape(q.strip())` first (medicines, stock, customers, orders, agent). Without it a search for `(` returns a server error and a phone search starting with `+` matches nothing.
- Audit any stock-changing path by writing to `transactions` with `type ∈ {in, out, transfer_in, transfer_out}` and the actor's `user_id`.
