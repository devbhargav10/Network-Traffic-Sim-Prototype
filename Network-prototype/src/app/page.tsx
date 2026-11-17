"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { DetectionDemo } from "./DetectionDemo";

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8001";
type Target = { name: string; ip: string; device_type: string };
type EventRow = { time: string; target: string; ip: string; protocol: string; destination: string; result: string; detail: string };
type Run = { id: string; status: string; target_name: string; target_ip: string; protocol: string; port: number | null; rate: number; duration: number; max_events: number; started_at: string; events: EventRow[] };

function errorText(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((item) => {
    if (item && typeof item === "object") {
      const issue = item as { loc?: unknown[]; msg?: string };
      return `${issue.loc?.slice(-1)[0] ?? "Request"}: ${issue.msg ?? "Invalid value"}`;
    }
    return String(item);
  }).join(" · ");
  return detail == null ? "The backend returned an unexpected response" : JSON.stringify(detail);
}

async function request(path: string, init?: RequestInit) {
  const response = await fetch(`${API}${path}`, { ...init, headers: { "Content-Type": "application/json", ...init?.headers } });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(errorText(data.detail) || `Backend returned ${response.status}`);
  return data;
}

export default function Home() {
  const [targets, setTargets] = useState<Target[]>([]);
  const [selected, setSelected] = useState("");
  const [backend, setBackend] = useState<"checking" | "online" | "outdated" | "offline">("checking");
  const [name, setName] = useState("");
  const [ip, setIp] = useState("");
  const [deviceType, setDeviceType] = useState("Wireless controller");
  const [port, setPort] = useState(443);
  const [protocol, setProtocol] = useState("TCP connect");
  const [path, setPath] = useState("/");
  const [rate, setRate] = useState(1);
  const [duration, setDuration] = useState(60);
  const [maxEvents, setMaxEvents] = useState(300);
  const [run, setRun] = useState<Run | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem("ndr-targets") || "[]") as Target[];
      setTargets(saved);
      if (saved.length) setSelected(saved[0].ip);
    } catch { localStorage.removeItem("ndr-targets"); }
  }, []);

  const refreshRun = useCallback(async (id: string) => {
    try { setRun(await request(`/api/runs/${id}`)); setBackend("online"); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Could not refresh simulation"); }
  }, []);

  useEffect(() => {
    let active = true;
    const check = () => fetch(`${API}/api/health`).then((r) => { if (!r.ok) throw new Error(); return r.json(); }).then((health) => { if (active) setBackend(health.supported_protocols?.includes("ICMP echo") ? "online" : "outdated"); }).catch(() => { if (active) setBackend("offline"); });
    check();
    const timer = window.setInterval(check, 4000);
    return () => { active = false; window.clearInterval(timer); };
  }, []);

  useEffect(() => {
    if (!run || (run.status !== "Running" && run.status !== "Stopping")) return;
    const timer = window.setInterval(() => refreshRun(run.id), 900);
    return () => window.clearInterval(timer);
  }, [run?.id, run?.status, refreshRun]);

  const activeTarget = targets.find((item) => item.ip === selected);
  const totalEvents = run?.events.length ?? 0;
  const reachable = useMemo(() => run?.events.filter((item) => item.result === "Reachable" || item.result === "Responded").length ?? 0, [run]);
  const elapsed = run ? Math.min(run.duration, Math.floor((Date.now() - Date.parse(run.started_at)) / 1000)) : 0;

  function saveTargets(next: Target[]) {
    setTargets(next);
    localStorage.setItem("ndr-targets", JSON.stringify(next));
  }

  async function addTarget(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setMessage("");
    try {
      const checked = await request("/api/targets/validate", { method: "POST", body: JSON.stringify({ name: name.trim(), ip: ip.trim(), device_type: deviceType }) });
      const target = checked.target as Target;
      const next = [...targets.filter((item) => item.ip !== target.ip), target];
      saveTargets(next); setSelected(target.ip); setName(""); setIp(""); setMessage(`${target.name} added to your lab targets.`);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Could not validate target"); }
  }

  async function startRun(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!activeTarget) return;
    setBusy(true); setMessage("");
    try {
      const created = await request("/api/runs", { method: "POST", body: JSON.stringify({ target_name: activeTarget.name, target_ip: activeTarget.ip, port: protocol === "ICMP echo" ? null : Number(port), protocol, duration: Number(duration), rate: Number(rate), max_events: Number(maxEvents), path }) });
      setRun(created); setMessage(`Simulation started for ${activeTarget.name} (${activeTarget.ip}).`);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Could not start simulation"); }
    finally { setBusy(false); }
  }

  async function stopRun() {
    if (!run) return;
    try { setRun(await request(`/api/runs/${run.id}/stop`, { method: "POST" })); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Could not stop simulation"); }
  }

  function exportCsv() {
    if (!run) return;
    const rows = [["timestamp UTC", "target", "target IP", "protocol", "destination", "result", "detail"], ...run.events.map((e) => [e.time, e.target, e.ip, e.protocol, e.destination, e.result, e.detail])];
    const csv = rows.map((row) => row.map((cell) => `"${String(cell ?? "").replaceAll('"', '""')}"`).join(",")).join("\r\n");
    const link = document.createElement("a"); link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" })); link.download = `${run.id.toLowerCase()}-events.csv`; link.click(); URL.revokeObjectURL(link.href);
  }

  return <main className="app-shell">
    <aside className="sidebar">
      <a href="#" className="brand"><span className="brand-mark"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12h4l3-8 4 16 3-8h4"/></svg></span><span>NDR <small>LAB</small></span></a>
      <div className="lab-label">LAB ENVIRONMENT</div><div className="lab-selector"><span className="lab-avatar">01</span><span><b>Private LAN</b><small>Authorized devices</small></span><span className="caret">⌄</span></div>
      <div className="nav-heading">SIMULATOR</div><a className="nav-link active" href="#targets"><span>◉</span>Device targets</a><a className="nav-link" href="#run-config"><span>⌘</span>Run configuration</a><a className="nav-link" href="#run-results"><span>≋</span>Event results</a><a className="nav-link" href="#detection-demo"><span>!</span>Alert demo</a>
      <div className="sidebar-spacer"/><div className="security-note"><span className="security-icon">✓</span><div><b>Private lab mode</b><p>Only RFC1918 IPv4 targets are accepted. Each run addresses one selected device.</p></div></div><div className="side-version">NDR LAN SIMULATOR <span>·</span> 1.0</div>
    </aside>
    <section className="workspace">
      <header className="topbar"><div className="crumb">Lab workspace <span>/</span> Device simulator</div><div className={`backend-state ${backend}`}><i/>{backend === "online" ? "BACKEND CONNECTED" : backend === "outdated" ? "BACKEND RESTART NEEDED" : backend === "offline" ? "BACKEND OFFLINE" : "CONNECTING"}</div></header>
      <div className="content">
        <div className="page-title"><div><div className="eyebrow">DEVICE TRAFFIC WORKBENCH</div><h1>Device simulator</h1><p>Configure a controlled traffic run against one authorized device on your private LAN.</p></div><div className="top-badge"><span>RFC1918 ONLY</span><span className="badge-divider"/><span>MAX 20 EVENTS / SEC</span></div></div>
        {backend === "offline" && <div className="backend-banner"><b>Backend is not running.</b> From this terminal, in the backend folder, run <code> .\start.ps1</code>.</div>}
        {backend === "outdated" && <div className="backend-banner"><b>Backend needs a restart to enable ICMP.</b> Press Ctrl+C in the backend terminal, then run <code> .\start.ps1</code> again.</div>}
        {message && <div className={`notice ${message.includes("added") || message.includes("started") ? "success" : ""}`} role="status"><span>{message.includes("added") || message.includes("started") ? "✓" : "!"}</span>{message}<button onClick={() => setMessage("")} aria-label="Dismiss">×</button></div>}

        <DetectionDemo/>

        <section className="target-section" id="targets"><div className="section-title"><div><h2>1. Choose a target device</h2><p>Save private lab devices here. A run can only address the selected IP.</p></div><span className="step-tag">TARGET</span></div>
          <div className="target-layout"><div className="target-list">{targets.length === 0 ? <div className="empty-target"><span className="empty-icon">⌖</span><b>No target devices yet</b><p>Add the WLC or device IP you are authorized to test.</p></div> : targets.map((target) => <button key={target.ip} className={`target-card ${selected === target.ip ? "chosen" : ""}`} onClick={() => setSelected(target.ip)}><span className="device-icon">{target.device_type === "Wireless controller" ? "⌁" : target.device_type === "Switch" ? "▤" : target.device_type === "Router" ? "⇄" : "▣"}</span><span className="device-copy"><b>{target.name}</b><small>{target.device_type}</small><code>{target.ip}</code></span><span className="selected-mark">{selected === target.ip ? "✓" : ""}</span><span className="remove-target" title="Remove target" onClick={(e) => {e.stopPropagation(); const next=targets.filter((x)=>x.ip!==target.ip);saveTargets(next);if(selected===target.ip)setSelected(next[0]?.ip||"");}}>×</span></button>)}</div>
            <form className="add-target" onSubmit={addTarget}><div className="form-heading"><b>Add a device</b><span>PRIVATE ADDRESS ONLY</span></div><label>Device name<input required maxLength={60} value={name} onChange={(e)=>setName(e.target.value)} placeholder="e.g. Building 2 WLC"/></label><div className="form-row"><label>IPv4 address<input required value={ip} onChange={(e)=>setIp(e.target.value)} placeholder="192.168.1.10" inputMode="decimal"/></label><label>Device type<select value={deviceType} onChange={(e)=>setDeviceType(e.target.value)}><option>Wireless controller</option><option>Switch</option><option>Router</option><option>Server</option><option>Other</option></select></label></div><button className="outline-button" disabled={backend!=="online"}>＋ Validate &amp; add device</button></form>
          </div>
        </section>
        <div className="main-grid"><section className="config-section" id="run-config"><div className="section-title"><div><h2>2. Configure traffic</h2><p>Choose the exact request type, destination port and run limits.</p></div><span className="step-tag">CONFIGURATION</span></div><form className="config-card" onSubmit={startRun}>
          <div className="selected-target"><span className="target-mini">⌖</span><span><small>SELECTED DESTINATION</small><b>{activeTarget ? `${activeTarget.name} · ${activeTarget.ip}` : "Choose or add a target above"}</b></span><span className="one-target">ONE TARGET</span></div>
          <div className="field-grid"><label>Traffic method<select value={protocol} onChange={(e)=>setProtocol(e.target.value)}><option>TCP connect</option><option>HTTP GET</option><option>HTTPS GET</option><option>ICMP echo</option></select><small>{protocol === "ICMP echo" ? "Sends one standard echo request to the selected device." : "Connections use the simulator host’s real interface IP."}</small></label>{protocol !== "ICMP echo" ? <label>Destination port<input type="number" min="1" max="65535" value={port} onChange={(e)=>setPort(Number(e.target.value))}/><small>Common WLC management port: 443</small></label> : <div className="icmp-note"><b>No port required</b><small>ICMP echo targets the selected device IP directly.</small></div>}{(protocol === "HTTP GET" || protocol === "HTTPS GET") && <label className="wide-field">Request path<input value={path} onChange={(e)=>setPath(e.target.value)} placeholder="/"/><small>Unauthenticated GET only. No credentials or form submissions.</small></label>}</div>
          <div className="field-grid limits-grid"><label>Run duration<select value={duration} onChange={(e)=>setDuration(Number(e.target.value))}><option value={15}>15 seconds</option><option value={30}>30 seconds</option><option value={60}>1 minute</option><option value={180}>3 minutes</option><option value={300}>5 minutes</option><option value={900}>15 minutes</option></select></label><label>Request rate <span className="value-hint">{rate} / sec</span><input type="range" min="0.1" max="20" step="0.1" value={rate} onChange={(e)=>setRate(Number(e.target.value))}/><small>Hard capped at 20 requests per second.</small></label><label>Maximum requests<input type="number" min="1" max="5000000" value={maxEvents} onChange={(e)=>setMaxEvents(Number(e.target.value))}/><small>Hard capped at 5,000 events.</small></label></div>
          <div className="config-footer"><div className="limit-copy"><span>✓</span>Private IPv4 validation · No source spoofing · Stop at any time</div><button className="run-button" disabled={!activeTarget || backend!=="online" || busy || run?.status==="Running" || run?.status==="Stopping"}>{busy ? "Starting…" : run?.status === "Running" || run?.status === "Stopping" ? "Simulation running" : "▶  Start simulation"}</button></div>
        </form></section>

        <section className="results-section" id="run-results"><div className="section-title"><div><h2>3. Run results</h2><p>Live responses from the selected device.</p></div><span className={`run-status ${run?.status === "Running" ? "running" : ""}`}><i/>{run?.status || "IDLE"}</span></div>
          <div className="results-card">{run ? <><div className="run-summary"><div><small>SIMULATION ID</small><b>{run.id}</b></div><div><small>DESTINATION</small><b>{run.target_ip}{run.port ? `:${run.port}` : ""}</b></div><div><small>METHOD</small><b>{run.protocol}</b></div></div><div className="result-stats"><div><small>Requests sent</small><b>{totalEvents}<span> / {run.max_events}</span></b></div><div><small>Responses received</small><b>{reachable}</b></div><div><small>Elapsed</small><b>{elapsed}<span> sec</span></b></div></div><div className="progress-track"><i style={{width:`${Math.min(100,Math.max((totalEvents/run.max_events)*100,(elapsed/run.duration)*100))}%`}}/></div><div className="result-actions"><span>{run.status === "Running" ? "Sending bounded checks to selected destination" : `Run ${run.status.toLowerCase()}`}</span><div>{run.events.length>0&&<button className="link-button" onClick={exportCsv}>↓ Export CSV</button>}{run.status==="Running"&&<button className="stop-button" onClick={stopRun}>■ Stop run</button>}</div></div></> : <div className="empty-results"><span className="empty-icon">≋</span><b>No simulation run yet</b><p>Choose a target, configure the request and start a run. Results appear here.</p></div>}</div>
        </section></div>

        <section className="events-section"><div className="section-title"><div><h2>Live event log</h2><p>Backend-recorded connection results and timestamps (UTC).</p></div><span className="event-count">{totalEvents} EVENTS</span></div><div className="events-card"><div className="table-scroll"><table><thead><tr><th>TIME (UTC)</th><th>DESTINATION</th><th>METHOD</th><th>RESULT</th><th>DETAIL</th></tr></thead><tbody>{run?.events.slice().reverse().slice(0,30).map((event,index)=><tr key={`${event.time}-${index}`}><td className="mono">{new Date(event.time).toLocaleTimeString("en-GB",{hour12:false,timeZone:"UTC"})}</td><td className="mono">{event.destination}</td><td>{event.protocol}</td><td><span className={`result-pill ${event.result.toLowerCase().replaceAll(" ","-")}`}>{event.result}</span></td><td className="detail-cell">{event.detail}</td></tr>)}</tbody></table>{(!run || run.events.length===0)&&<div className="table-empty">Waiting for the first device response…</div>}</div><div className="table-foot">{run ? `Showing up to 30 of ${totalEvents} events for ${run.target_ip}` : "No device traffic has been generated."}<span>Target restricted to {run?.target_ip || "selected private IP"}</span></div></div></section>
        <footer className="footer"><span>NDR LAB <span>·</span> Device traffic simulator</span><span>Only sends configured checks to the selected private IPv4 target.</span></footer>
      </div>
    </section>
  </main>;
}
