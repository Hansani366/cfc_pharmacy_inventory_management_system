# How to Run on Windows

This guide runs the CFC Pharmacy Operations Platform on a Windows 10 or Windows 11 computer. Run every command in **PowerShell**.

The app has three parts: the React web app (served by Nginx), the FastAPI back end and a MongoDB database.

## 1. Install the tools

| Tool | Needed for | Install command |
| --- | --- | --- |
| Git | Both ways | `winget install Git.Git` |
| Docker Desktop | Both ways | `winget install Docker.DockerDesktop` |
| Python 3.12 | Way B | `winget install Python.Python.3.12` |
| Node.js 24 | Way B | Download the Node.js 24 LTS installer from https://nodejs.org |

After the installs:

1. Close PowerShell and open it again, so it finds the new commands.
2. Open Docker Desktop once. If it asks to install or update WSL 2, accept and restart Windows. Wait until it shows **Engine running**.

Get the code:

```powershell
git clone <repository URL> CFC_Pharmacy_Inventory_Management_System
cd CFC_Pharmacy_Inventory_Management_System
```

## 2. Way A: run everything with Docker (recommended)

```powershell
Copy-Item .env.example .env
notepad .env
```

In `.env` set `JWT_SECRET` to a long random value. This command makes one:

```powershell
[guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
```

Save and close Notepad. Then:

```powershell
docker compose up -d --build
docker compose ps
```

Wait until `pharmacy_mongo` shows "healthy". The first start takes up to a minute. Then open **http://localhost:8083** (the app uses port 8083, not port 80).

Log in with a seeded account:

| Role | Email | Password |
| --- | --- | --- |
| Admin | `admin@pharmacy.local` | `admin123` |
| Pharmacist | `maharagama@cfcpharmacy.local` | `pharma123` |
| Pharmacist | `kandy@cfcpharmacy.local` | `pharma123` |

The accounts are made only when the database is empty. To change them, edit `.env`, then run `docker compose down -v` and start again.

| Task | Command |
| --- | --- |
| Read the API logs | `docker compose logs -f backend` |
| Restart the API after a code change | `docker compose up -d --build backend` |
| Stop the app (keep the data) | `docker compose down` |
| Stop and delete all data | `docker compose down -v` |

## 3. Way B: run the API and the web app on your computer

Use this way to see your changes to the web app at once. MongoDB still runs in Docker. Use three PowerShell windows.

**Window 1: MongoDB on localhost:27017**

```powershell
docker run -d --name cfc-mongo-dev -p 127.0.0.1:27017:27017 `
  -e MONGO_INITDB_ROOT_USERNAME=root -e MONGO_INITDB_ROOT_PASSWORD=rootpass mongo:7
```

Next time start it with `docker start cfc-mongo-dev`.

**Window 2: the API on http://localhost:8000**

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:MONGO_URI = "mongodb://root:rootpass@localhost:27017/pharmacy?authSource=admin"
$env:JWT_SECRET = "local-dev-secret-change-me-0123456789abcdef"
uvicorn app.main:app --reload --port 8000
```

Use Python 3.12. The pinned packages may not install on a newer Python. Next time you only need the `Activate.ps1`, `$env:` and `uvicorn` lines.

This way the admin email is `admin@cfcpharmacy.local` with the password `admin123`, because the API does not read the root `.env` file. The API docs are at http://localhost:8000/docs.

**Window 3: the web app on http://localhost:5173**

```powershell
cd frontend
npm install
$env:VITE_API_BASE = "http://localhost:8000/api"
npm run dev
```

Open http://localhost:5173. Stop each part with `Ctrl+C`. Stop MongoDB with `docker stop cfc-mongo-dev`.

## 4. Problems and fixes

| Problem | Fix |
| --- | --- |
| `.\.venv\Scripts\Activate.ps1 cannot be loaded` or `npm : running scripts is disabled` | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once. Then open PowerShell again. |
| `error during connect` or `docker daemon is not running` | Start Docker Desktop and wait for **Engine running**. |
| The page shows a login error after a change in `.env` | The users are made only once. Run `docker compose down -v` and start again. |
| Port 8083 is already in use | Find the program with `netstat -ano \| findstr :8083`, or change `"8083:80"` in `docker-compose.yml` on your computer only. |
| `pip install` fails on a package | Check that `python --version` in the venv shows 3.12. Delete `.venv` and make it again with `py -3.12`. |
