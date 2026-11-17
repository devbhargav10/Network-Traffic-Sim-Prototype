# NDR LAN Traffic Simulator

A full-stack, target-oriented LAN simulator. The Next.js frontend manages private lab targets and run settings. The FastAPI backend performs bounded TCP connection checks, ICMP echo requests, or HTTP(S) GET requests from the host running the backend, records each actual result, and streams it to the UI by polling the run API.

## Requirements

- Windows 10/11
- Python 3.11+
- Node.js 20+

## Start the app

Open two PowerShell terminals in the project directory.

**Terminal 1 — backend (127.0.0.1:8001), from the project root:**

```powershell
.\start-backend.ps1
```

If your terminal is already inside the `backend` folder, run ` .\start.ps1` there.
s

**Terminal 2 — frontend (localhost:3002):**

```powershell
npm install
npm run dev
```

Open http://localhost:3002. The API health page is at http://127.0.0.1:8001/api/health.

## Use

1. Add a device name, private IPv4 address, and device type. The backend validates the address.
2. Select one saved target. A run can only address that selected IP.
3. Choose TCP connect, ICMP echo, or an unauthenticated HTTP(S) GET, then set the duration, rate, and event cap. ICMP sends ordinary echo requests to the selected device IP and requires no port.
4. Start the run, watch actual connection results, stop early if needed, or export the event log as CSV.

Targets are kept in this browser's local storage. Run records live in backend memory and reset when the backend restarts.

The **Detection alert demo** is a separate browser-only presentation replay. It plots a synthetic 174 flows/sec peak and reveals example alert categories locally; it sends no traffic and does not generate alerts in an external NDR collector.

## Guardrails

- Only RFC1918 private IPv4 addresses are accepted (`10/8`, `172.16/12`, `192.168/16`).
- One target per active simulation; only the configured IP and, where applicable, port are contacted.
- Hard backend limits: 20 requests/sec, 5,000 requests/run, and 3,600 seconds/run. UI defaults are 1 request/sec, 300 events, and 60 seconds.
- ICMP mode sends one echo request per event to the selected target. HTTP modes issue unauthenticated GET requests only. No credentials, configuration changes, scans, source spoofing, or packet floods.
- The backend binds to loopback. The frontend and API use ports 3002 and 8001.

Use only with devices you own or are authorized to test. This is a bounded availability-check simulator, not a high-volume stress or denial-of-service tool.
