"use client";

import { Settings2 } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PageHeader } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { ErrorState, Loading } from "@/components/ui/states";
import { useAsync } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import type { Scenario } from "@/lib/types";
import { formatDuration } from "@/lib/utils";

export function ScenarioLibrary() {
  const list = useAsync(() => api.scenarios.list(), []);
  const [open, setOpen] = useState<Scenario | null>(null);

  if (list.loading && !list.data) return <Loading label="Loading scenarios…" />;
  if (list.error && !list.data) return <ErrorState message={list.error} onRetry={list.reload} />;

  return (
    <>
      <PageHeader
        title="Scenarios"
        description="Scenario definitions and their bounded configuration. In Phase 1 every scenario runs as a logical simulation; no packets are sent."
      />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {list.data!.map((s) => (
          <Panel key={s.id} className="flex flex-col">
            <div className="flex-1 p-4">
              <div className="flex items-start justify-between gap-2">
                <h2 className="text-sm font-semibold">{s.name}</h2>
                <Badge tone={s.enabled ? "ok" : "neutral"}>{s.enabled ? "enabled" : "disabled"}</Badge>
              </div>
              <p className="mt-2 text-sm text-muted">{s.description}</p>
              <div className="mt-3 flex flex-wrap gap-1.5">
                <Badge tone="accent">{s.protocol}</Badge>
                <Badge tone={s.safety_classification === "synthetic-only" ? "warn" : "neutral"}>{s.safety_classification}</Badge>
                <Badge>max {formatDuration(s.max_duration_seconds)}</Badge>
                {s.requires_service_target && <Badge>needs lab {s.requires_service_target.toUpperCase()} server</Badge>}
              </div>
              <p className="num mt-3 text-[11px] text-muted">ID: {s.id}</p>
            </div>
            <div className="border-t border-line p-2">
              <Button variant="ghost" size="sm" className="w-full" onClick={() => setOpen(s)}>
                <Settings2 className="h-4 w-4" aria-hidden /> View configuration
              </Button>
            </div>
          </Panel>
        ))}
      </div>

      {open && (
        <Modal open onOpenChange={(o) => !o && setOpen(null)} title={open.name} description="Default configuration and enforced limits" wide>
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
                <th className="py-2 font-medium">Setting</th>
                <th className="py-2 font-medium">Default</th>
                <th className="py-2 font-medium">Allowed range</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {open.config_schema.map((f) => (
                <tr key={f.key}>
                  <td className="py-2">
                    {f.label}
                    {f.help && <div className="text-xs text-muted">{f.help}</div>}
                  </td>
                  <td className="num py-2">
                    {f.default} {f.unit}
                  </td>
                  <td className="num py-2 text-muted">
                    {f.min} – {f.max} {f.unit}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-4 text-xs text-muted">
            Limits are enforced by the backend. Scenario settings are chosen per experiment in the Experiments workflow.
          </p>
        </Modal>
      )}
    </>
  );
}
