"use client";

import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { EmptyState } from "@/components/ui/states";
import { formatBits, formatCompact, formatNumber, formatTime } from "@/lib/utils";
import type { HostActivity, ProtocolShare, TimelineEntry, TrafficPoint } from "@/lib/types";

const GRID = "#262E38";
const MUTED = "#8B96A3";
export const PROTO_COLORS: Record<string, string> = {
  ICMP: "#4FD8C4",
  TCP: "#5B9CF5",
  UDP: "#F5A623",
  DNS: "#B48CF2",
  HTTP: "#3ECF8E",
};

const tooltipStyle = {
  contentStyle: { background: "#151A21", border: "1px solid #262E38", borderRadius: 6, fontSize: 12, color: "#E6E9EE" },
  labelStyle: { color: MUTED },
  itemStyle: { color: "#E6E9EE" },
};

function ChartBox({ children, empty, emptyText }: { children: React.ReactElement; empty: boolean; emptyText: string }) {
  if (empty) {
    return (
      <div className="flex h-56 items-center justify-center">
        <EmptyState title="No data yet" hint={emptyText} />
      </div>
    );
  }
  return (
    <div className="h-56 w-full px-2 pb-2 pt-3" data-testid="chart">
      <ResponsiveContainer width="100%" height="100%" minWidth={0}>
        {children}
      </ResponsiveContainer>
    </div>
  );
}

const NO_RUN = "Start a simulated experiment to produce simulated metrics.";

export function SeriesChart({ points, kind }: { points: TrafficPoint[]; kind: "pps" | "bps" | "flows" }) {
  const color = kind === "pps" ? "#4FD8C4" : kind === "bps" ? "#5B9CF5" : "#B48CF2";
  const fmt = kind === "bps" ? formatBits : formatCompact;
  const data = points.map((p) => ({ t: p.t, v: p[kind] }));
  return (
    <ChartBox empty={data.length === 0} emptyText={NO_RUN}>
      <AreaChart data={data} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id={`g-${kind}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity={0.35} />
            <stop offset="100%" stopColor={color} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="t" tickFormatter={formatTime} stroke={MUTED} fontSize={11} tickLine={false} minTickGap={40} />
        <YAxis stroke={MUTED} fontSize={11} tickLine={false} axisLine={false} width={56} tickFormatter={(v: number) => fmt(v)} />
        <Tooltip {...tooltipStyle} labelFormatter={(l) => formatTime(String(l))} formatter={(v) => [fmt(Number(v)), kind]} />
        <Area type="monotone" dataKey="v" stroke={color} strokeWidth={1.75} fill={`url(#g-${kind})`} isAnimationActive={false} />
      </AreaChart>
    </ChartBox>
  );
}

export function ProtocolChart({ data }: { data: ProtocolShare[] }) {
  const total = data.reduce((s, d) => s + d.packets, 0);
  return (
    <ChartBox empty={total === 0} emptyText={NO_RUN}>
      <PieChart>
        <Pie data={data} dataKey="packets" nameKey="protocol" innerRadius="55%" outerRadius="85%" stroke="#151A21" strokeWidth={2} isAnimationActive={false}>
          {data.map((d) => (
            <Cell key={d.protocol} fill={PROTO_COLORS[d.protocol] ?? "#8B96A3"} />
          ))}
        </Pie>
        <Tooltip {...tooltipStyle} formatter={(v, n) => [`${formatNumber(Number(v))} pkts (${((Number(v) / total) * 100).toFixed(1)}%)`, String(n)]} />
      </PieChart>
    </ChartBox>
  );
}

export function ProtocolLegend({ data }: { data: ProtocolShare[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 px-4 pb-3 text-xs text-muted">
      {data.map((d) => (
        <li key={d.protocol} className="flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-sm" style={{ background: PROTO_COLORS[d.protocol] ?? "#8B96A3" }} aria-hidden />
          {d.protocol} <span className="num text-fg">{formatCompact(d.packets)}</span>
        </li>
      ))}
    </ul>
  );
}

export function HostActivityChart({ data }: { data: HostActivity[] }) {
  const rows = data.slice(0, 8).map((d) => ({ ...d, name: d.hostname.replace("NTS-HOST-", "H-") }));
  return (
    <ChartBox empty={rows.length === 0} emptyText={NO_RUN}>
      <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 12, left: 4, bottom: 0 }}>
        <CartesianGrid stroke={GRID} horizontal={false} />
        <XAxis type="number" stroke={MUTED} fontSize={11} tickLine={false} tickFormatter={(v: number) => formatCompact(v)} />
        <YAxis type="category" dataKey="name" stroke={MUTED} fontSize={11} tickLine={false} axisLine={false} width={48} />
        <Tooltip {...tooltipStyle} cursor={{ fill: "#262E3855" }} formatter={(v) => [formatNumber(Number(v)), "packets"]} />
        <Bar dataKey="packets" fill="#4FD8C4" radius={[0, 3, 3, 0]} isAnimationActive={false} />
      </BarChart>
    </ChartBox>
  );
}

/** Horizontal timeline of experiments (simulated runs) positioned on a shared time axis. */
export function TimelineChart({ entries }: { entries: TimelineEntry[] }) {
  const toMs = (s: string) => new Date(/[zZ]|[+-]\d{2}:?\d{2}$/.test(s) ? s : `${s}Z`).getTime();
  const rows = entries.filter((e) => e.started_at);
  if (rows.length === 0) {
    return (
      <div className="flex h-40 items-center justify-center">
        <EmptyState title="No experiment activity" hint="Simulated experiments appear here once started." />
      </div>
    );
  }
  const now = Date.now();
  const spans = rows.map((e) => {
    const s = toMs(e.started_at!);
    const end = e.ended_at ? toMs(e.ended_at) : Math.min(now, s + e.duration_seconds * 1000);
    return { e, s, end: Math.max(end, s + 1000) };
  });
  const min = Math.min(...spans.map((x) => x.s));
  const max = Math.max(...spans.map((x) => x.end), min + 1000);
  const range = max - min;
  const color = (st: string) => (st === "completed" ? "#3ECF8E" : st === "cancelled" ? "#F0555C" : "#4FD8C4");
  return (
    <ol className="space-y-1.5 px-4 py-3" aria-label="Experiment timeline">
      {spans.slice(-8).map(({ e, s, end }) => (
        <li key={e.id} className="grid grid-cols-[8rem_1fr] items-center gap-3 text-xs">
          <span className="truncate text-muted" title={e.name}>
            {e.name}
          </span>
          <div className="relative h-4 rounded bg-bg">
            <div
              className="absolute top-0 h-4 rounded"
              style={{ left: `${((s - min) / range) * 100}%`, width: `${Math.max(((end - s) / range) * 100, 1.5)}%`, background: color(e.status) }}
              title={`${e.status} · ${e.duration_seconds}s`}
            />
          </div>
        </li>
      ))}
    </ol>
  );
}
