"use client";

import { useEffect } from "react";

import { HostActivityChart, ProtocolChart, ProtocolLegend, SeriesChart, TimelineChart } from "@/components/analytics/Charts";
import { Badge, SimulatedBadge } from "@/components/ui/badge";
import { Panel, PanelHeader, PageHeader } from "@/components/ui/card";
import { Notice } from "@/components/ui/notice";
import { ErrorState, Loading } from "@/components/ui/states";
import { useAnalytics } from "@/hooks/useAnalytics";
import { useAsync } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import { formatBits, formatNumber } from "@/lib/utils";

export function AnalyticsView() {
  const traffic = useAsync(() => api.analytics.traffic(), []);
  const live = useAnalytics();
  const { reload } = traffic;
  const running = live.snapshot?.running_experiments;
  useEffect(() => {
    if (running !== undefined) reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [running]);

  if (traffic.loading && !traffic.data) return <Loading label="Loading analytics…" />;
  if (traffic.error && !traffic.data) return <ErrorState message={traffic.error} onRetry={traffic.reload} />;

  const points = live.points.length ? live.points : traffic.data!.points;
  const protocols = live.snapshot?.protocol_distribution ?? traffic.data!.protocol_distribution;
  const hosts = live.snapshot?.host_activity ?? traffic.data!.host_activity;

  return (
    <>
      <PageHeader
        title="Traffic Analytics"
        description="Live metrics streamed over WebSocket from the internal logical simulation."
        actions={
          <>
            <Badge tone={live.state === "open" ? "ok" : "warn"}>stream: {live.state}</Badge>
            <SimulatedBadge />
          </>
        }
      />
      <Notice tone="warn" title="Synthetic demonstration metrics" className="mb-4">
        {traffic.data!.note} Observed Cisco SNA telemetry is not yet integrated; a future real traffic engine will publish measured values through the same
        interface, labelled separately.
      </Notice>

      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[
          ["Simulated pkts/s", formatNumber(live.snapshot?.pps ?? 0)],
          ["Simulated bandwidth", formatBits(live.snapshot?.bps ?? 0)],
          ["Simulated flows", formatNumber(live.snapshot?.flows ?? 0)],
          ["Running simulations", formatNumber(live.snapshot?.running_experiments ?? 0)],
        ].map(([k, v]) => (
          <div key={k} className="rounded-lg border border-line bg-panel p-4">
            <div className="text-xs font-medium uppercase tracking-wide text-muted">{k}</div>
            <div className="num mt-2 text-2xl">{v}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <Panel>
          <PanelHeader title="Simulated packets per second" right={<SimulatedBadge />} />
          <SeriesChart points={points} kind="pps" />
        </Panel>
        <Panel>
          <PanelHeader title="Simulated bytes per second" sub="Shown in bits/s" right={<SimulatedBadge />} />
          <SeriesChart points={points} kind="bps" />
        </Panel>
        <Panel>
          <PanelHeader title="Simulated flow count" right={<SimulatedBadge />} />
          <SeriesChart points={points} kind="flows" />
        </Panel>
        <Panel>
          <PanelHeader title="Protocol distribution" right={<SimulatedBadge />} />
          <ProtocolChart data={protocols} />
          <ProtocolLegend data={protocols} />
        </Panel>
        <Panel>
          <PanelHeader title="Host activity" right={<SimulatedBadge />} />
          <HostActivityChart data={hosts} />
        </Panel>
        <Panel>
          <PanelHeader title="Scenario timeline" right={<SimulatedBadge label="LOGICAL SIMULATION" />} />
          <TimelineChart entries={traffic.data!.timeline} />
        </Panel>
      </div>
    </>
  );
}
