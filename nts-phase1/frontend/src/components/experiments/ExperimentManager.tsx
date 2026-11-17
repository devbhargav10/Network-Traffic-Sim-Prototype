"use client";

import { Copy, Eye, Pencil, Play, Plus, Square, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { ExperimentForm } from "@/components/experiments/ExperimentForm";
import { Badge, SimulatedBadge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PageHeader } from "@/components/ui/card";
import { ConfirmDialog, Modal } from "@/components/ui/dialog";
import { Select } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { EmptyState, ErrorState, Loading } from "@/components/ui/states";
import { useAsync } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import type { Experiment, ExperimentInput } from "@/lib/types";
import { formatBytes, formatDateTime, formatDuration, formatNumber } from "@/lib/utils";

const PAGE_SIZE = 10;
const EDITABLE = ["draft", "configured", "ready"];

export function ExperimentManager() {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("");
  const list = useAsync(() => api.experiments.list({ page, page_size: PAGE_SIZE, status }), [page, status], 2000);
  const refs = useAsync(async () => {
    const [scenarios, hostPage, devices] = await Promise.all([api.scenarios.list(), api.hosts.list({ page_size: 100 }), api.devices.list()]);
    return { scenarios, hosts: hostPage.items, devices };
  }, []);

  const [editing, setEditing] = useState<Experiment | "new" | null>(null);
  const [viewing, setViewing] = useState<Experiment | null>(null);
  const [deleting, setDeleting] = useState<Experiment | null>(null);
  const [busy, setBusy] = useState(false);

  // Keep the open detail dialog current while a simulation is running.
  const current = viewing ? (list.data?.items.find((e) => e.id === viewing.id) ?? viewing) : null;
  useEffect(() => {
    if (page > 1 && list.data && list.data.items.length === 0) setPage(1);
  }, [list.data, page]);

  async function act(fn: () => Promise<unknown>, ok: string) {
    setBusy(true);
    try {
      await fn();
      toast.success(ok);
      list.reload();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Action failed");
    } finally {
      setBusy(false);
    }
  }

  async function save(v: ExperimentInput) {
    if (editing && editing !== "new") {
      await api.experiments.update(editing.id, v);
      toast.success("Experiment updated");
    } else {
      await api.experiments.create(v);
      toast.success("Experiment created");
    }
    setEditing(null);
    list.reload();
  }

  const items = list.data?.items ?? [];

  return (
    <>
      <PageHeader
        title="Experiments"
        description="Create, run and review experiments. Starting an experiment executes a logical simulation only — no packets are sent."
        actions={
          <Button variant="primary" onClick={() => setEditing("new")} disabled={!refs.data}>
            <Plus className="h-4 w-4" aria-hidden /> New experiment
          </Button>
        }
      />

      <Panel>
        <div className="flex items-center gap-2 border-b border-line p-3">
          <Select aria-label="Filter by state" className="w-44" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            <option value="">All states</option>
            {["draft", "configured", "ready", "simulated", "completed", "cancelled"].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </Select>
          <span className="ml-auto"><SimulatedBadge label="LOGICAL SIMULATION" /></span>
        </div>

        {list.loading && !list.data ? (
          <Loading label="Loading experiments…" />
        ) : list.error && !list.data ? (
          <ErrorState message={list.error} onRetry={list.reload} />
        ) : items.length === 0 ? (
          <EmptyState title="No experiments" hint="Create an experiment to choose a scenario, hosts and an authorized destination." />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[960px] text-left text-sm" data-testid="experiment-table">
                <thead>
                  <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
                    <th className="px-4 py-2.5 font-medium">Name</th>
                    <th className="px-2 py-2.5 font-medium">Scenario</th>
                    <th className="px-2 py-2.5 font-medium">Destination</th>
                    <th className="px-2 py-2.5 font-medium">Hosts</th>
                    <th className="px-2 py-2.5 font-medium">Duration</th>
                    <th className="px-2 py-2.5 font-medium">State</th>
                    <th className="px-2 py-2.5 font-medium">Started</th>
                    <th className="px-4 py-2.5 text-right font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {items.map((e) => (
                    <tr key={e.id} className="hover:bg-panel-2/60">
                      <td className="px-4 py-2 font-medium">{e.name}</td>
                      <td className="px-2 py-2 text-muted">{e.scenario_name ?? "—"}</td>
                      <td className="num px-2 py-2">{e.device_name ? `${e.device_name} · ${e.device_ip}` : "—"}</td>
                      <td className="num px-2 py-2">{e.host_count}</td>
                      <td className="num px-2 py-2">{formatDuration(e.duration_seconds)}</td>
                      <td className="px-2 py-2">
                        <div className="flex items-center gap-2">
                          <StatusBadge status={e.status} />
                          {e.status === "simulated" && (
                            <div className="h-1 w-14 rounded bg-bg" aria-label="progress">
                              <div className="h-1 rounded bg-accent" style={{ width: `${e.progress * 100}%` }} />
                            </div>
                          )}
                        </div>
                      </td>
                      <td className="num px-2 py-2 text-muted">{formatDateTime(e.started_at)}</td>
                      <td className="px-4 py-2">
                        <div className="flex justify-end gap-1">
                          {e.status === "ready" && (
                            <Button size="icon" variant="ghost" aria-label={`Start simulation ${e.name}`} title="Start simulated experiment" disabled={busy} onClick={() => act(() => api.experiments.start(e.id), `${e.name} started (logical simulation)`)}>
                              <Play className="h-4 w-4 text-ok" />
                            </Button>
                          )}
                          {e.status === "simulated" && (
                            <Button size="icon" variant="ghost" aria-label={`Stop simulation ${e.name}`} title="Stop simulated experiment" disabled={busy} onClick={() => act(() => api.experiments.stop(e.id), `${e.name} stopped`)}>
                              <Square className="h-4 w-4 text-danger" />
                            </Button>
                          )}
                          <Button size="icon" variant="ghost" aria-label={`View ${e.name}`} onClick={() => setViewing(e)}>
                            <Eye className="h-4 w-4" />
                          </Button>
                          {EDITABLE.includes(e.status) && (
                            <Button size="icon" variant="ghost" aria-label={`Edit ${e.name}`} onClick={() => setEditing(e)}>
                              <Pencil className="h-4 w-4" />
                            </Button>
                          )}
                          <Button size="icon" variant="ghost" aria-label={`Duplicate ${e.name}`} title="Duplicate configuration" onClick={() => act(() => api.experiments.duplicate(e.id), "Configuration duplicated as a new draft")}>
                            <Copy className="h-4 w-4" />
                          </Button>
                          {EDITABLE.includes(e.status) && (
                            <Button size="icon" variant="ghost" aria-label={`Delete ${e.name}`} onClick={() => setDeleting(e)}>
                              <Trash2 className="h-4 w-4 text-danger" />
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={list.data!.page} pages={list.data!.pages} total={list.data!.total} pageSize={PAGE_SIZE} onPage={setPage} />
          </>
        )}
      </Panel>

      {editing && refs.data && (
        <Modal open onOpenChange={(o) => !o && setEditing(null)} title={editing === "new" ? "New experiment" : `Edit ${editing.name}`} wide>
          <ExperimentForm
            initial={editing === "new" ? undefined : editing}
            scenarios={refs.data.scenarios}
            hosts={refs.data.hosts}
            devices={refs.data.devices}
            onSubmit={save}
            onCancel={() => setEditing(null)}
          />
        </Modal>
      )}

      {current && (
        <Modal open onOpenChange={(o) => !o && setViewing(null)} title={current.name} description={current.description || undefined} wide>
          <div className="mb-4 grid gap-2 sm:grid-cols-3">
            <Provenance label="Logical simulation" active={current.mode === "logical_simulation" && current.status !== "draft"} tone="accent" />
            <Provenance label="Real network traffic" active={current.real_traffic_generated} tone="danger" note="never in Phase 1" />
            <Provenance label="Observed SNA telemetry" active={current.sna_telemetry_observed} tone="ok" note="not integrated yet" />
          </div>
          <dl className="grid grid-cols-[9rem_1fr] gap-y-2 text-sm">
            {(
              [
                ["Scenario", current.scenario_name ?? "—"],
                ["Destination", current.device_name ? `${current.device_name} (${current.device_ip})` : "—"],
                ["Hosts", String(current.host_count)],
                ["Duration", formatDuration(current.duration_seconds)],
                ["Intensity", current.intensity],
                ["Started", formatDateTime(current.started_at)],
                ["Ended", formatDateTime(current.ended_at)],
                ["Stop reason", current.stop_reason ?? "—"],
                ["Simulated packets", `${formatNumber(current.simulated_packets)} (SIMULATED)`],
                ["Simulated bytes", `${formatBytes(current.simulated_bytes)} (SIMULATED)`],
                ["Notes", current.notes || "—"],
              ] as [string, string][]
            ).map(([k, val]) => (
              <div key={k} className="contents">
                <dt className="text-muted">{k}</dt>
                <dd className="num break-words">{val}</dd>
              </div>
            ))}
            <dt className="text-muted">State</dt>
            <dd>
              <StatusBadge status={current.status} />
            </dd>
            {Object.keys(current.scenario_config).length > 0 && (
              <>
                <dt className="text-muted">Settings</dt>
                <dd className="num text-xs">{Object.entries(current.scenario_config).map(([k, val]) => `${k}=${val}`).join("  ")}</dd>
              </>
            )}
          </dl>
          {current.readiness_issues.length > 0 && (
            <ul className="mt-4 list-disc space-y-1 rounded border border-warn/40 bg-warn/5 p-3 pl-7 text-sm text-warn">
              {current.readiness_issues.map((i) => (
                <li key={i}>{i}</li>
              ))}
            </ul>
          )}
        </Modal>
      )}

      <ConfirmDialog
        open={!!deleting}
        onOpenChange={(o) => !o && setDeleting(null)}
        title="Delete experiment?"
        description={deleting ? `"${deleting.name}" will be permanently removed.` : undefined}
        confirmLabel="Delete"
        destructive
        busy={busy}
        onConfirm={async () => {
          if (!deleting) return;
          await act(() => api.experiments.remove(deleting.id), "Experiment deleted");
          setDeleting(null);
        }}
      />
    </>
  );
}

function Provenance({ label, active, tone, note }: { label: string; active: boolean; tone: "accent" | "danger" | "ok"; note?: string }) {
  return (
    <div className="rounded border border-line bg-panel-2 p-2.5">
      <div className="text-[11px] uppercase tracking-wide text-muted">{label}</div>
      <div className="mt-1">
        <Badge tone={active ? tone : "neutral"}>{active ? "yes" : "no"}</Badge>
        {note && !active && <span className="ml-2 text-[11px] text-muted">{note}</span>}
      </div>
    </div>
  );
}
