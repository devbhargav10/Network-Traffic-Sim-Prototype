"use client";

import { Eye, Pencil, Plus, ShieldCheck, ShieldOff, Star, Trash2, Wifi } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { DeviceForm } from "@/components/devices/DeviceForm";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PageHeader } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { ConfirmDialog, Modal } from "@/components/ui/dialog";
import { Notice } from "@/components/ui/notice";
import { EmptyState, ErrorState, Loading } from "@/components/ui/states";
import { useAsync } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import type { DeviceInput, NetworkDevice } from "@/lib/types";
import { DEVICE_TYPE_LABELS, formatDateTime } from "@/lib/utils";

export function DeviceManager() {
  const list = useAsync(() => api.devices.list(), []);
  const [editing, setEditing] = useState<NetworkDevice | "new" | null>(null);
  const [viewing, setViewing] = useState<NetworkDevice | null>(null);
  const [deleting, setDeleting] = useState<NetworkDevice | null>(null);
  const [authorizing, setAuthorizing] = useState<NetworkDevice | null>(null);
  const [revoking, setRevoking] = useState<NetworkDevice | null>(null);
  const [ack, setAck] = useState(false);
  const [busy, setBusy] = useState(false);

  async function run(fn: () => Promise<unknown>, ok: string, close: () => void) {
    setBusy(true);
    try {
      await fn();
      toast.success(ok);
      close();
      list.reload();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Action failed");
    } finally {
      setBusy(false);
    }
  }

  async function save(v: DeviceInput) {
    if (editing && editing !== "new") {
      const before = editing;
      const after = await api.devices.update(before.id, v);
      toast.success(`Device ${after.name} updated`);
      if (before.authorization_status === "authorized" && after.authorization_status !== "authorized") {
        toast.warning("IP changed: authorization was reset");
      }
    } else {
      await api.devices.create(v);
      toast.success(`Device ${v.name} added (not yet authorized)`);
    }
    setEditing(null);
    list.reload();
  }

  const devices = list.data ?? [];

  return (
    <>
      <PageHeader
        title="Network Devices"
        description="Authorized lab destinations for experiments. Adding a device never scans or probes it."
        actions={
          <Button variant="primary" onClick={() => setEditing("new")}>
            <Plus className="h-4 w-4" aria-hidden /> Add device
          </Button>
        }
      />

      <Notice className="mb-4" title="An IP address alone does not prove traffic will be monitored">
        A device must be explicitly authorized before it can be an experiment destination. Even then, entering an IP does not prove that traffic from the
        simulated hosts will traverse a network point visible to Cisco Secure Network Analytics (SPAN / NetFlow). Verify the path separately. A device
        management IP is not necessarily an appropriate traffic destination.
      </Notice>

      <Panel>
        {list.loading && !list.data ? (
          <Loading label="Loading devices…" />
        ) : list.error && !list.data ? (
          <ErrorState message={list.error} onRetry={list.reload} />
        ) : devices.length === 0 ? (
          <EmptyState
            title="No network devices configured"
            hint="Add a lab device by its private IP address, then authorize it as an experiment destination."
            action={
              <Button variant="primary" size="sm" onClick={() => setEditing("new")}>
                Add device
              </Button>
            }
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-left text-sm" data-testid="device-table">
              <thead>
                <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
                  <th className="px-4 py-2.5 font-medium">Name</th>
                  <th className="px-2 py-2.5 font-medium">IP address</th>
                  <th className="px-2 py-2.5 font-medium">Type</th>
                  <th className="px-2 py-2.5 font-medium">Role</th>
                  <th className="px-2 py-2.5 font-medium">Authorization</th>
                  <th className="px-2 py-2.5 font-medium">Authorized at</th>
                  <th className="px-4 py-2.5 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {devices.map((d) => (
                  <tr key={d.id} className="hover:bg-panel-2/60">
                    <td className="px-4 py-2 font-medium">
                      <span className="flex items-center gap-2">
                        {d.name}
                        {d.is_default_destination && <Badge tone="accent">default</Badge>}
                      </span>
                    </td>
                    <td className="num px-2 py-2">{d.ip_address}</td>
                    <td className="px-2 py-2">{DEVICE_TYPE_LABELS[d.device_type]}</td>
                    <td className="px-2 py-2 text-muted">{d.role || "—"}</td>
                    <td className="px-2 py-2">
                      <StatusBadge status={d.authorization_status} />
                    </td>
                    <td className="num px-2 py-2 text-muted">{formatDateTime(d.authorized_at)}</td>
                    <td className="px-4 py-2">
                      <div className="flex justify-end gap-1">
                        {d.authorization_status === "authorized" ? (
                          <>
                            <Button size="icon" variant="ghost" aria-label={`Revoke authorization for ${d.name}`} title="Revoke authorization" onClick={() => setRevoking(d)}>
                              <ShieldOff className="h-4 w-4 text-warn" />
                            </Button>
                            <Button
                              size="icon"
                              variant="ghost"
                              aria-label={`Set ${d.name} as default destination`}
                              title="Set as default destination"
                              disabled={d.is_default_destination}
                              onClick={() => run(() => api.devices.setDefault(d.id), `${d.name} is now the default destination`, () => {})}
                            >
                              <Star className="h-4 w-4" />
                            </Button>
                          </>
                        ) : (
                          <Button size="icon" variant="ghost" aria-label={`Authorize ${d.name}`} title="Authorize as experiment destination" onClick={() => { setAck(false); setAuthorizing(d); }}>
                            <ShieldCheck className="h-4 w-4 text-ok" />
                          </Button>
                        )}
                        <Button
                          size="icon"
                          variant="ghost"
                          aria-label={`Test reachability of ${d.name} (not available)`}
                          title="Reachability testing is a future feature"
                          disabled
                        >
                          <Wifi className="h-4 w-4" />
                        </Button>
                        <Button size="icon" variant="ghost" aria-label={`View ${d.name}`} onClick={() => setViewing(d)}>
                          <Eye className="h-4 w-4" />
                        </Button>
                        <Button size="icon" variant="ghost" aria-label={`Edit ${d.name}`} onClick={() => setEditing(d)}>
                          <Pencil className="h-4 w-4" />
                        </Button>
                        <Button size="icon" variant="ghost" aria-label={`Delete ${d.name}`} onClick={() => setDeleting(d)}>
                          <Trash2 className="h-4 w-4 text-danger" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      {editing && (
        <Modal open onOpenChange={(o) => !o && setEditing(null)} title={editing === "new" ? "Add network device" : `Edit ${editing.name}`} wide>
          <DeviceForm initial={editing === "new" ? undefined : editing} onSubmit={save} onCancel={() => setEditing(null)} />
        </Modal>
      )}

      {viewing && (
        <Modal open onOpenChange={(o) => !o && setViewing(null)} title={viewing.name} description={viewing.note}>
          <dl className="grid grid-cols-[9rem_1fr] gap-y-2 text-sm">
            {(
              [
                ["IP address", viewing.ip_address],
                ["Type", DEVICE_TYPE_LABELS[viewing.device_type]],
                ["Role", viewing.role || "—"],
                ["Lab subnet", viewing.lab_subnet ?? "—"],
                ["Interface", viewing.network_interface ?? "—"],
                ["Description", viewing.description || "—"],
                ["Authorized at", formatDateTime(viewing.authorized_at)],
                ["Authorized by", viewing.authorized_by ?? "—"],
                ["Revoked at", formatDateTime(viewing.revoked_at)],
                ["Created", formatDateTime(viewing.created_at)],
              ] as [string, string][]
            ).map(([k, val]) => (
              <div key={k} className="contents">
                <dt className="text-muted">{k}</dt>
                <dd className="num break-words">{val}</dd>
              </div>
            ))}
            <dt className="text-muted">Authorization</dt>
            <dd>
              <StatusBadge status={viewing.authorization_status} />
            </dd>
          </dl>
        </Modal>
      )}

      <ConfirmDialog
        open={!!authorizing}
        onOpenChange={(o) => !o && setAuthorizing(null)}
        title="Authorize experiment destination"
        description={authorizing ? `${authorizing.name} (${authorizing.ip_address})` : undefined}
        confirmLabel="Authorize destination"
        busy={busy}
        confirmDisabled={!ack}
        onConfirm={() => authorizing && run(() => api.devices.authorize(authorizing.id), `${authorizing.name} authorized`, () => setAuthorizing(null))}
      >
        <div className="space-y-3 text-sm text-muted">
          <p>
            Authorizing allows experiments to target this address. NTS will not scan or contact it. The authorization time is recorded and can be revoked at any time.
          </p>
          <label className="flex cursor-pointer items-start gap-2.5 rounded border border-line bg-panel-2 p-3 text-fg">
            <Checkbox className="mt-0.5" checked={ack} onChange={(e) => setAck(e.target.checked)} />
            <span>
              I confirm this is a private lab device I am permitted to use as a destination, and I understand an IP address alone does not prove that
              traffic will traverse the monitored network.
            </span>
          </label>
        </div>
      </ConfirmDialog>

      <ConfirmDialog
        open={!!revoking}
        onOpenChange={(o) => !o && setRevoking(null)}
        title="Revoke authorization?"
        description={revoking ? `${revoking.name} will no longer be a valid destination. Running simulations targeting it are stopped.` : undefined}
        confirmLabel="Revoke"
        destructive
        busy={busy}
        onConfirm={() => revoking && run(() => api.devices.revoke(revoking.id), `Authorization for ${revoking.name} revoked`, () => setRevoking(null))}
      />

      <ConfirmDialog
        open={!!deleting}
        onOpenChange={(o) => !o && setDeleting(null)}
        title="Delete device?"
        description={deleting ? `${deleting.name} (${deleting.ip_address}) will be removed.` : undefined}
        confirmLabel="Delete"
        destructive
        busy={busy}
        onConfirm={() => deleting && run(() => api.devices.remove(deleting.id), `Device ${deleting.name} deleted`, () => setDeleting(null))}
      />
    </>
  );
}
