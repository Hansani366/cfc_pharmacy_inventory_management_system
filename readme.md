# Pharmacy Inventory Management System

A multi-branch pharmacy inventory system built with **React + Vite + Tailwind CSS** on the front end, **FastAPI + Python** on the back end, **MongoDB** for storage, and **nginx** as the front door. Everything runs through **Docker Compose**.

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

| Role                          | Email                | Password  |
|-------------------------------|----------------------|-----------|
| Admin                         | admin@pharmacy.local | admin123  |
| Pharmacist (Main / Colombo)   | main@pharmacy.local  | pharma123 |
| Pharmacist (Branch 2 / Kandy) | kandy@pharmacy.local | pharma123 |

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
