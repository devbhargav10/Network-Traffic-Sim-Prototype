"use client";

import { Badge } from "@/components/ui/badge";
import { Panel, PanelHeader, PageHeader } from "@/components/ui/card";
import { Notice } from "@/components/ui/notice";
import { ErrorState, Loading } from "@/components/ui/states";
import { useAsync } from "@/hooks/useAsync";
import { API_URL, api } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";

export function SettingsView() {
  const health = useAsync(() => api.health(), []);
  const events = useAsync(() => api.events(50), []);

  return (
    <>
      <PageHeader title="Settings" description="Read-only runtime information. Configuration is set through environment files (see README)." />
      <div className="grid gap-4 xl:grid-cols-2">
        <Panel>
          <PanelHeader title="Runtime" />
          {health.loading && !health.data ? (
            <Loading />
          ) : health.error ? (
            <ErrorState message={health.error} onRetry={health.reload} />
          ) : (
            <dl className="divide-y divide-line text-sm">
              {(
                [
                  ["Backend URL", API_URL],
                  ["Environment", health.data!.environment],
                  ["Version", health.data!.version],
                  ["Logical lab subnet", health.data!.lab_subnet],
                  ["Traffic mode", health.data!.traffic_mode],
                ] as [string, string][]
              ).map(([k, v]) => (
                <div key={k} className="flex justify-between px-4 py-2.5">
                  <dt className="text-muted">{k}</dt>
                  <dd className="num">{v}</dd>
                </div>
              ))}
              <div className="flex justify-between px-4 py-2.5">
                <dt className="text-muted">Real traffic engine</dt>
                <dd>
                  <Badge>not present</Badge>
                </dd>
              </div>
            </dl>
          )}
        </Panel>
        <Panel>
          <PanelHeader title="Safety posture" />
          <ul className="list-disc space-y-1.5 px-8 py-4 text-sm text-muted">
            <li>No packets are generated in Phase 1; experiments are logical simulations.</li>
            <li>Destinations must be single private (RFC1918) IPv4 addresses and explicitly authorized.</li>
            <li>No scanning, probing, spoofing, reflection or amplification features exist.</li>
            <li>High intensity is disabled; scenario rates are capped by backend ceilings.</li>
            <li>A global emergency stop halts all simulations and blocks new starts.</li>
          </ul>
          <div className="px-4 pb-4">
            <Notice>Observed Cisco SNA telemetry correlation is planned for a later phase.</Notice>
          </div>
        </Panel>
        <Panel className="xl:col-span-2">
          <PanelHeader title="Audit log" sub="Most recent 50 events" />
          {events.loading && !events.data ? (
            <Loading />
          ) : events.error ? (
            <ErrorState message={events.error} onRetry={events.reload} />
          ) : (
            <ul className="max-h-96 divide-y divide-line overflow-y-auto text-sm">
              {events.data!.map((e) => (
                <li key={e.id} className="flex flex-wrap items-baseline gap-x-3 px-4 py-2">
                  <span className="num w-36 shrink-0 text-xs text-muted">{formatDateTime(e.timestamp)}</span>
                  <Badge>{e.event_type}</Badge>
                  <span>{e.message}</span>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>
    </>
  );
}
