"use client";

import { Activity, Boxes, FlaskConical, Gauge, Network, Radio, Server, Sigma } from "lucide-react";
import { useEffect } from "react";

import { HostActivityChart, ProtocolChart, ProtocolLegend, SeriesChart, TimelineChart } from "@/components/analytics/Charts";
import { StatCard } from "@/components/dashboard/StatCard";
import { Badge, SimulatedBadge, StatusBadge } from "@/components/ui/badge";
import { Panel, PanelHeader, PageHeader } from "@/components/ui/card";
import { Notice } from "@/components/ui/notice";
import { ErrorState, Loading } from "@/components/ui/states";
import { useAnalytics } from "@/hooks/useAnalytics";
import { useAsync } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import { formatBits, formatCompact, formatDateTime, formatNumber } from "@/lib/utils";

export function Overview() {
  const overview = useAsync(() => api.analytics.overview(), [], 4000);
  const traffic = useAsync(() => api.analytics.traffic(), []);
  const health = useAsync(() => api.health(), [], 5000);
  const live = useAnalytics();
  const { reload: reloadTraffic } = traffic;

  // Refresh server-side aggregates when a run starts or finishes.
  const running = live.snapshot?.running_experiments;
  useEffect(() => {
    if (running !== undefined) reloadTraffic();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [running]);

  if (overview.loading && !overview.data) return <Loading label="Loading overview…" />;
  if (overview.error && !overview.data) return <ErrorState message={overview.error} onRetry={overview.reload} />;
  const o = overview.data!;

  const pps = live.snapshot?.pps ?? o.current_pps;
  const bps = live.snapshot?.bps ?? o.current_bps;
  const points = live.points.length ? live.points : (traffic.data?.points.map((p) => ({ ...p })) ?? []);
  const protocols = live.snapshot?.protocol_distribution ?? traffic.data?.protocol_distribution ?? [];
  const hostActivity = live.snapshot?.host_activity ?? traffic.data?.host_activity ?? [];

  return (
    <>
      <PageHeader
        title="Overview"
        description="Management and logical-simulation status for the lab traffic simulator."
        actions={<SimulatedBadge label="ALL TRAFFIC METRICS SIMULATED" />}
      />

      <Notice tone="warn" title="No real network traffic is generated in Phase 1" className="mb-5">
        Experiments run an internal logical simulation only. Charts show SIMULATED values — they are not network measurements and not Cisco Secure
        Network Analytics telemetry.
      </Notice>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Simulated hosts" value={formatNumber(o.total_hosts)} icon={Server} hint="logical identities" />
        <StatCard label="Active hosts" value={formatNumber(o.active_hosts)} icon={Activity} hint="enabled" />
        <StatCard label="Network devices" value={formatNumber(o.configured_devices)} icon={Network} hint={`${o.authorized_devices} authorized`} />
        <StatCard label="Running experiments" value={formatNumber(o.running_experiments)} icon={Radio} />
        <StatCard label="Packets generated" value={formatCompact(o.total_simulated_packets)} icon={Sigma} simulated />
        <StatCard label="Packets / sec" value={formatNumber(pps)} icon={Gauge} simulated />
        <StatCard label="Bandwidth" value={formatBits(bps)} icon={Boxes} simulated />
        <StatCard label="Total experiments" value={formatNumber(o.total_experiments)} icon={FlaskConical} />
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <Panel>
          <PanelHeader title="Traffic volume over time" sub="Bandwidth" right={<SimulatedBadge />} />
          <SeriesChart points={points} kind="bps" />
        </Panel>
        <Panel>
          <PanelHeader title="Packets per second" right={<SimulatedBadge />} />
          <SeriesChart points={points} kind="pps" />
        </Panel>
        <Panel>
          <PanelHeader title="Protocol distribution" right={<SimulatedBadge />} />
          <ProtocolChart data={protocols} />
          <ProtocolLegend data={protocols} />
        </Panel>
        <Panel>
          <PanelHeader title="Host activity" sub="Top simulated hosts by packets" right={<SimulatedBadge />} />
          <HostActivityChart data={hostActivity} />
        </Panel>
      </div>

      <Panel className="mt-4">
        <PanelHeader title="Experiment activity timeline" right={<SimulatedBadge label="LOGICAL SIMULATION" />} />
        <TimelineChart entries={traffic.data?.timeline ?? []} />
      </Panel>

      <div className="mt-4 grid gap-4 lg:grid-cols-2 xl:grid-cols-4">
        <Panel>
          <PanelHeader title="Active experiments" />
          <ul className="divide-y divide-line">
            {o.active_experiments.length === 0 && <li className="px-4 py-6 text-center text-xs text-muted">None running</li>}
            {o.active_experiments.map((e) => {
              const l = live.snapshot?.active.find((a) => a.id === e.id);
              return (
                <li key={e.id} className="px-4 py-2.5 text-sm">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate">{e.name}</span>
                    <StatusBadge status="simulated" />
                  </div>
                  <div className="mt-2 h-1 rounded bg-bg">
                    <div className="h-1 rounded bg-accent transition-all" style={{ width: `${(l?.progress ?? 0) * 100}%` }} />
                  </div>
                </li>
              );
            })}
          </ul>
        </Panel>
        <Panel>
          <PanelHeader title="Recently finished" />
          <ul className="divide-y divide-line">
            {o.recent_completed.length === 0 && <li className="px-4 py-6 text-center text-xs text-muted">No finished experiments</li>}
            {o.recent_completed.map((e) => (
              <li key={e.id} className="flex items-center justify-between gap-2 px-4 py-2.5 text-sm">
                <div className="min-w-0">
                  <div className="truncate">{e.name}</div>
                  <div className="text-xs text-muted">{formatDateTime(e.ended_at)}</div>
                </div>
                <StatusBadge status={e.status} />
              </li>
            ))}
          </ul>
        </Panel>
        <Panel>
          <PanelHeader title="Recent system events" />
          <ul className="max-h-64 divide-y divide-line overflow-y-auto">
            {o.recent_events.length === 0 && <li className="px-4 py-6 text-center text-xs text-muted">No events</li>}
            {o.recent_events.map((e) => (
              <li key={e.id} className="px-4 py-2 text-xs">
                <div className="text-fg">{e.message}</div>
                <div className="num mt-0.5 text-muted">{formatDateTime(e.timestamp)}</div>
              </li>
            ))}
          </ul>
        </Panel>
        <Panel>
          <PanelHeader title="Backend health" />
          <dl className="space-y-2 px-4 py-3 text-xs">
            {health.error && <p className="text-danger">{health.error}</p>}
            {health.data && (
              <>
                <Row k="API" v={<Badge tone={health.data.status === "ok" ? "ok" : "danger"}>{health.data.status}</Badge>} />
                <Row k="Database" v={<Badge tone={health.data.database === "ok" ? "ok" : "danger"}>{health.data.database}</Badge>} />
                <Row k="Live stream" v={<Badge tone={live.state === "open" ? "ok" : "warn"}>{live.state}</Badge>} />
                <Row k="Traffic mode" v={<span className="num">{health.data.traffic_mode}</span>} />
                <Row k="Real traffic engine" v={<Badge>not present</Badge>} />
                <Row k="Emergency stop" v={<Badge tone={health.data.emergency_stop_active ? "danger" : "neutral"}>{health.data.emergency_stop_active ? "ACTIVE" : "clear"}</Badge>} />
                <Row k="Version" v={<span className="num">{health.data.version}</span>} />
              </>
            )}
          </dl>
        </Panel>
      </div>
    </>
  );
}

function Row({ k, v }: { k: string; v: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between">
      <dt className="text-muted">{k}</dt>
      <dd>{v}</dd>
    </div>
  );
}
