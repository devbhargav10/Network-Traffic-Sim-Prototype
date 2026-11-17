"use client";

import { useEffect, useState } from "react";

const flows = [
  76, 84, 79, 91, 72, 86, 81, 88, 75, 94, 80, 85, 77, 90, 83, 73,
  89, 78, 93, 82, 87, 74, 90, 84, 79, 92, 82, 96, 102, 111, 124, 139,
  153, 168, 174, 171, 160, 148, 132, 119, 108, 96, 88, 82, 86, 79, 84, 81,
];
const alerts = [
  { name: "Concern index", value: "73", tone: "high" },
  { name: "Target index", value: "92", tone: "high" },
  { name: "Recon", value: "4", tone: "medium" },
  { name: "C&C", value: "2", tone: "high" },
  { name: "Exploitation", value: "1", tone: "high" },
  { name: "DDoS source", value: "2", tone: "critical" },
  { name: "Data hoarding", value: "3", tone: "medium" },
  { name: "Exfiltration", value: "1", tone: "high" },
  { name: "Policy violation", value: "6", tone: "medium" },
  { name: "Anomaly", value: "12", tone: "high" },
];

function FlowChart({ count }: { count: number }) {
  const width = 760;
  const height = 230;
  const left = 42;
  const right = 12;
  const top = 16;
  const bottom = 183;
  const chartWidth = width - left - right;
  const chartHeight = bottom - top;
  const visible = Math.max(2, count);
  const points = flows.slice(0, visible).map((value, index) => ({
    x: left + (index / (flows.length - 1)) * chartWidth,
    y: bottom - (value / 200) * chartHeight,
  }));
  const line = points.map((p) => `${p.x},${p.y}`).join(" ");
  const area = points.length ? `M ${points[0].x},${bottom} L ${points.map((p) => `${p.x},${p.y}`).join(" L ")} L ${points[points.length - 1].x},${bottom} Z` : "";
  const peak = count > 34 ? points[34] : null;
  const thresholdY = bottom - (120 / 200) * chartHeight;

  return <div className="detection-chart-wrap">
    <svg className="detection-chart" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" role="img" aria-label={`Synthetic flow replay. Peak ${peak ? 174 : Math.max(...flows.slice(0, visible))} flows per second; illustrative DDoS threshold 120 flows per second.`}>
      <title>Synthetic flow replay — illustrative alert peak</title>
      <desc>Flow rate rises from about 80 to a synthetic peak of 174 flows per second, crosses an illustrative 120 flows per second threshold, then returns to baseline.</desc>
      {[0, 50, 100, 150, 200].map((tick) => {
        const y = bottom - (tick / 200) * chartHeight;
        return <g key={tick}><line x1={left} x2={width - right} y1={y} y2={y} className="detection-gridline"/><text x={left - 8} y={y + 4} textAnchor="end" className="detection-axis-label">{tick}</text></g>;
      })}
      <line x1={left} x2={width - right} y1={thresholdY} y2={thresholdY} className="detection-threshold"/>
      <text x={width - right - 2} y={thresholdY - 6} textAnchor="end" className="detection-threshold-label">Illustrative threshold · 120</text>
      {points.length > 1 && <path d={area} className="detection-area"/>}
      {points.length > 1 && <polyline points={line} className="detection-line"/>}
      {peak && <g><circle cx={peak.x} cy={peak.y} r="5" className="detection-peak"/><text x={peak.x} y={peak.y - 11} textAnchor="middle" className="detection-peak-label">174</text></g>}
      {["−30s", "−24s", "−18s", "−12s", "−6s", "Now"].map((label, index) => <text key={label} x={left + (index / 5) * chartWidth} y="212" textAnchor={index === 0 ? "start" : index === 5 ? "end" : "middle"} className="detection-axis-label">{label}</text>)}
      <text x="8" y="14" className="detection-axis-title">Flows/sec</text>
    </svg>
  </div>;
}

export function DetectionDemo() {
  const [running, setRunning] = useState(false);
  const [count, setCount] = useState(28);
  const complete = count >= flows.length;
  const peak = Math.max(...flows.slice(0, count));
  const alertsVisible = count >= 35;

  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(() => setCount((current) => Math.min(flows.length, current + 1)), 260);
    return () => window.clearInterval(timer);
  }, [running]);

  useEffect(() => {
    if (complete) setRunning(false);
  }, [complete]);

  function replay() {
    if (complete || count <= 28) setCount(28);
    setRunning(true);
  }

  return <section id="detection-demo" className="detection-demo" aria-labelledby="detection-demo-title">
    <div className="detection-demo-heading"><div><div className="eyebrow">PRESENTATION MODE</div><h2 id="detection-demo-title">Detection alert demo</h2><p>Synthetic flow replay with a visible peak and example alert categories.</p></div><div className="demo-controls"><span className="synthetic-badge"><i/>SYNTHETIC · NO PACKETS SENT</span><button type="button" className="demo-button" onClick={running ? () => setRunning(false) : replay}>{running ? "Pause replay" : complete ? "Replay demo" : count > 28 ? "Resume replay" : "▶  Start alert demo"}</button></div></div>
      <div className="detection-demo-grid">
      <div className="detection-chart-panel"><div className="detection-chart-header"><div><b>Flow collection trend</b><span>Illustrative sensor feed · 30 second window</span></div><div className="peak-readout"><strong>{peak}</strong><span>peak flows/sec</span></div></div><FlowChart count={count}/><div className="chart-footer"><span><i className="chart-key"/>Synthetic flow rate</span><span>{complete ? "Replay complete" : running ? "Replay in progress" : "Ready to replay"}</span></div></div>
      <div className="detection-alert-panel"><div className="alert-panel-head"><div><b>Alarming hosts</b><span>Example detections from this replay</span></div><span className="alert-count">{alertsVisible ? "10" : "DEMO"}</span></div><div className="alert-grid" aria-live="polite">{alerts.map((alert) => <div className={`alert-cell ${alertsVisible ? "alert-fired" : ""}`} key={alert.name}><span className={`alert-mark ${alert.tone}`}>{alert.tone === "critical" ? "!" : "•"}</span><span className="alert-name">{alert.name}</span><strong>{alertsVisible ? alert.value : "—"}</strong></div>)}</div><div className="alert-disclaimer">{alertsVisible ? "Example alert values are generated locally for presentation." : "Start replay to reveal the example detection alerts."}</div></div>
    </div>
  </section>;
}
