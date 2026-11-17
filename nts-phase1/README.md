# Network Traffic Simulator (NTS) — Phase 1

Management and simulation-control foundation for an authorized physical lab network
(Cisco Secure Network Analytics, NetFlow/IPFIX + SPAN).

> **Phase 1 sends NO network traffic.** Experiments run an internal *logical simulation*.
> Every metric is labelled **SIMULATED** and is neither a network measurement nor Cisco SNA telemetry.

* Backend: Python 3.11+, FastAPI, Pydantic, SQLAlchemy, SQLite, WebSockets
* Frontend: Next.js 15, TypeScript, Tailwind CSS, Recharts, Lucide

## Windows setup (PowerShell)

Prerequisites: Python 3.11+ (`py --version`), Node.js 20+ (`node --version`).

### 1. Backend
```powershell
cd backend
py -3.11 -m venv .venv          # or: python -m venv .venv
.\.venv\Scripts\Activate.ps1    # if blocked: Set-ExecutionPolicy -Scope Process Bypass
pip install -r requirements-dev.txt
Copy-Item .env.example .env
python run.py
```
Backend: <http://127.0.0.1:8000> · API docs: <http://127.0.0.1:8000/docs>

On first start SQLite (`nts.db`) is created and **50 logical hosts** (`NTS-HOST-001`…`050`,
192.168.250.11–60) plus 7 scenarios are seeded once. Restarts keep your data; deleted seeded hosts are not re-created.

### 2. Frontend (second PowerShell window)
```powershell
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev
```
Open <http://127.0.0.1:3000>. For a production build: `npm run build; npm run start`.

## Tests and checks
```powershell
cd backend;  pytest                       # 55 tests
cd frontend; npm test; npm run lint; npm run typecheck; npm run build
```

## Configuration
`backend/.env` (see `.env.example`): `DATABASE_URL`, `APP_HOST` (default `127.0.0.1`), `APP_PORT`,
`ENVIRONMENT`, `LOG_LEVEL`, `CORS_ORIGINS`, `LAB_SUBNET` (logical host subnet, default `192.168.250.0/24`),
`DEFAULT_HOST_COUNT`. Changing `LAB_SUBNET` only affects a fresh database.
`frontend/.env.local`: `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000`.
To reset all data stop the backend and delete `backend/nts.db`.

## Database strategy
Tables are created with `create_all` at startup; seeding is guarded by a marker in `app_meta`.
Introduce Alembic migrations before changing the schema in later phases.

## Safety model
* Destinations: single private RFC1918 IPv4 only. Public, multicast, broadcast, unspecified, loopback,
  link-local and CIDR input are rejected (UI + API).
* New devices are **unauthorized**. Authorization needs explicit confirmation plus an acknowledgement that an IP alone
  does not prove traffic traverses the monitored network; time is stored and it can be revoked. Changing an authorized
  device's IP resets authorization. Revoking stops running simulations targeting it.
* No automatic scanning/probing: "test reachability" is a disabled placeholder (API returns 501).
* Intensity `high` is rejected; scenario rates/durations are bounded by backend ceilings; unknown settings rejected.
* Global **emergency stop** (top bar / `POST /api/emergency-stop`) halts all runs and blocks new starts until cleared.
* All activity is written to an audit log (Settings page, `GET /api/events`). CORS and the WebSocket origin are limited to the local frontend.
* Host records are logical identities only; this machine does not own those IPs.

## API
`GET /api/health` · `/api/hosts` (CRUD, `/bulk`, `/meta`) · `/api/devices` (CRUD, `/authorize`, `/revoke`, `/set-default`,
`/test-reachability`) · `GET /api/scenarios[/{id}]` · `/api/experiments` (CRUD, `/duplicate`, `/start`, `/stop`) ·
`GET /api/analytics/overview|traffic` · `WS /ws/analytics`.

Experiment states: `draft → configured → ready → simulated → completed | cancelled`
(derived from completeness: scenario+hosts+destination selected → configured; authorized destination and no issues → ready).

## Project layout
```
backend/app/{core,models,schemas,api/routes,services,websocket}, backend/tests
frontend/src/{app,components/{layout,dashboard,hosts,devices,scenarios,experiments,analytics,ui},lib,hooks,test}
```

## Known limitations (Phase 1)
* No real traffic engine; reachability test, SNA correlation and authentication are not implemented.
* Single-process, in-memory simulation state (a restart cancels running simulations, recorded in history).
* `http`/`dns` scenarios only require a destination of type *Server*; no service verification.
* Shadcn-style components are hand-written (no shadcn CLI); Select/Checkbox are native elements.

## Phase 2 ideas
Reviewed bounded traffic engine behind the `TrafficEngine` interface (rate ceilings, allowlist, emergency stop),
explicit reachability check on user action, Alembic migrations, authentication, SNA API correlation, per-flow export.
