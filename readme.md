# CFC Pharmacy Operations Platform

A multi-branch CFC Pharmacy operations platform — inventory, customers, prescription review, chat-placed orders & reservations, and feedback triage — built with **React + Vite + Tailwind CSS** on the front end, **FastAPI + Python** on the back end, **MongoDB** for storage, and **nginx** as the front door. Everything runs through **Docker Compose**. (The repo and deploy names still use the original "Inventory Management System" title.)

## Features

- Multi-branch operation (admin sees all, pharmacists are scoped to their branch)
- Medicines catalog with categories, suppliers, manufacturers, reorder levels
- Per-branch stock tracking with batches and expiry dates
- Stock-in / Stock-out / Branch-to-branch transfers (atomic with audit trail)
- Low-stock & expiring-soon alerts
- Dashboard with key metrics
- JWT authentication with `admin` and `pharmacist` roles
- Seed data loaded on first run for instant demo

## Quick start

```bash
cp .env.example .env             # tweak secrets if you like
docker compose up --build
```

Once the services are healthy, open **http://localhost** in your browser.

### Default credentials

The first run seeds one admin, a chat-agent service account, and two flagship pharmacist accounts. The other 52 branches exist but have no pharmacist login — the admin can create those via the user management page.

| Role       | Email                            | Password    | Branch                                    |
| ---------- | -------------------------------- | ----------- | ----------------------------------------- |
| Admin      | `admin@pharmacy.local`           | `admin123`  | — (all branches)                          |
| Admin (service) | `agent@pharmacy.local`      | `agent123`  | — (used by the chat AI agent, not humans) |
| Pharmacist | `maharagama@cfcpharmacy.local`   | `pharma123` | Maharagama Mega Pharmacy                  |
| Pharmacist | `kandy@cfcpharmacy.local`        | `pharma123` | Kandy (CFC Healthcare Premium Pharmacy)   |

Override the defaults via `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `PHARMACIST_PASSWORD`, `AGENT_EMAIL`, and `AGENT_PASSWORD` in `.env`. Seeding only runs when the `users` collection is empty, so changes to the seed config after first boot require `docker compose down -v` to take effect.

> Change these in `.env` before deploying anywhere real.

## Architecture

```
Browser  ──▶  nginx (frontend container)  ──▶  FastAPI backend  ──▶  MongoDB
                 │
                 └── also serves the built React SPA on /
```

- `frontend` builds the React app and serves it with nginx, which also reverse-proxies `/api/*` to the backend.
- `backend` is FastAPI + Motor (async Mongo) + JWT.
- `mongo` uses a named volume so data survives `docker compose down`.

## Reset everything

```bash
docker compose down -v   # also wipes the Mongo volume
docker compose up --build
```

## Local development tips

- Backend reload: edit files under `backend/` and run `docker compose restart backend`.
- Frontend dev (without nginx): `cd frontend && npm install && npm run dev` (you'll need to expose the backend port or run nginx separately).

## License

Internal demo — adapt as needed.
