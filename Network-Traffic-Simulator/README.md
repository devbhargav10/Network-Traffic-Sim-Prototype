# Network Traffic Simulator (NTS)

A Windows-friendly Phase 1 lab application for managing logical hosts, authorized private lab devices, scenario definitions, internal experiments, and clearly labelled synthetic analytics.

**Safety boundary:** Phase 1 does not send packets, scan networks, spoof source addresses, or interact with entered device IPs. Device reachability checks are intentionally not implemented. The IP field is an inventory/authorization record, not proof that traffic should be sent to that device.

## Requirements
- Windows 10/11
- Python 3.11+
- Node.js 20+ (LTS recommended)
- npm

## Quick start (PowerShell)

From the project root:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\setup.ps1
```

Then open two PowerShell terminals.

Backend:
```powershell
.\scripts\start-backend.ps1
```

Frontend:
```powershell
.\scripts\start-frontend.ps1
```

Open:
- Dashboard: http://localhost:3000
- API docs: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/api/health

## Manual setup

Backend:
```powershell
py -3 -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install --upgrade pip
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --app-dir backend
```

Frontend:
```powershell
cd frontend
npm install
npm run dev
```

## Phase 1 features
- Dashboard with synthetic demo metrics.
- 50 seeded logical host identities in `192.168.250.0/24`.
- Host create/edit/delete/enable/disable and search.
- Private IPv4 device inventory and explicit authorization/revocation.
- Scenario catalogue.
- Draft/configured/internal-simulation experiment lifecycle.
- WebSocket synthetic analytics feed.
- SQLite persistence.
- Backend tests.

## Important network architecture note
Adding a switch/router management IP does not cause traffic to traverse that device. Later real-traffic work must separately identify authorized traffic destinations, source workers, routing path, NetFlow/IPFIX exporters, and SPAN sensor interfaces. SNA visibility must be verified on the actual monitored path.

## Configuration
Backend defaults to `127.0.0.1:8000` and SQLite at `backend/nts.db`.
Frontend uses `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000`.

## Tests
```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend\tests -q
```

## Current limitations
This is a complete Phase 1 foundation, not a physical traffic generator. Analytics are synthetic and labelled accordingly. No network packets are generated.
