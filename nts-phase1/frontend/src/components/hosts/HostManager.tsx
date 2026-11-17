"use client";

import { Plus, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { HostForm } from "@/components/hosts/HostForm";
import { HostTable } from "@/components/hosts/HostTable";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PageHeader } from "@/components/ui/card";
import { ConfirmDialog, Modal } from "@/components/ui/dialog";
import { Input, Select } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { EmptyState, ErrorState, Loading } from "@/components/ui/states";
import { useAsync } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import type { Host, HostInput } from "@/lib/types";
import { formatDateTime } from "@/lib/utils";

const PAGE_SIZE = 10;

export function HostManager() {
  const [page, setPage] = useState(1);
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [os, setOs] = useState("");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [editing, setEditing] = useState<Host | "new" | null>(null);
  const [viewing, setViewing] = useState<Host | null>(null);
  const [deleting, setDeleting] = useState<Host | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const t = setTimeout(() => {
      setSearch(searchInput);
      setPage(1);
    }, 250);
    return () => clearTimeout(t);
  }, [searchInput]);

  const meta = useAsync(() => api.hosts.meta(), []);
  const list = useAsync(
    () => api.hosts.list({ page, page_size: PAGE_SIZE, search, status, os }),
    [page, search, status, os],
  );

  const hosts = list.data?.items ?? [];

  async function save(v: HostInput) {
    if (editing && editing !== "new") {
      await api.hosts.update(editing.id, v);
      toast.success(`Host ${v.hostname} updated`);
    } else {
      await api.hosts.create(v);
      toast.success(`Host ${v.hostname} added`);
    }
    setEditing(null);
    list.reload();
  }

  async function remove() {
    if (!deleting) return;
    setBusy(true);
    try {
      await api.hosts.remove(deleting.id);
      toast.success(`Host ${deleting.hostname} deleted`);
      setDeleting(null);
      setSelected((s) => {
        const n = new Set(s);
        n.delete(deleting.id);
        return n;
      });
      list.reload();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Delete failed");
    } finally {
      setBusy(false);
    }
  }

  async function bulk(action: "enable" | "disable") {
    try {
      const r = await api.hosts.bulk([...selected], action);
      toast.success(`${r.updated} host(s) ${action}d${r.skipped.length ? `, ${r.skipped.length} skipped` : ""}`);
      if (r.reason) toast.warning(r.reason);
      setSelected(new Set());
      list.reload();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Bulk action failed");
    }
  }

  function toggle(id: string) {
    setSelected((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });
  }

  function toggleAll(all: boolean) {
    setSelected((s) => {
      const n = new Set(s);
      hosts.forEach((h) => (all ? n.add(h.id) : n.delete(h.id)));
      return n;
    });
  }

  return (
    <>
      <PageHeader
        title="Hosts"
        description="Logical simulated host identities. They are inventory records only — not physical endpoints, and this machine does not own these IP addresses."
        actions={
          <Button variant="primary" onClick={() => setEditing("new")} disabled={!meta.data}>
            <Plus className="h-4 w-4" aria-hidden /> Add host
          </Button>
        }
      />

      <Panel>
        <div className="flex flex-wrap items-center gap-2 border-b border-line p-3">
          <div className="relative min-w-[200px] flex-1 sm:max-w-xs">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted" aria-hidden />
            <Input aria-label="Search hosts" placeholder="Search hostname, IP, MAC…" className="pl-8" value={searchInput} onChange={(e) => setSearchInput(e.target.value)} />
          </div>
          <Select aria-label="Filter by status" className="w-36" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            <option value="">All statuses</option>
            <option value="enabled">Enabled</option>
            <option value="disabled">Disabled</option>
          </Select>
          <Select aria-label="Filter by operating system" className="w-48" value={os} onChange={(e) => { setOs(e.target.value); setPage(1); }}>
            <option value="">All operating systems</option>
            {meta.data?.operating_systems.map((o) => (
              <option key={o}>{o}</option>
            ))}
          </Select>
          {selected.size > 0 && (
            <div className="ml-auto flex items-center gap-2 text-xs">
              <span className="text-muted">{selected.size} selected</span>
              <Button size="sm" onClick={() => bulk("enable")}>Enable</Button>
              <Button size="sm" onClick={() => bulk("disable")}>Disable</Button>
              <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>Clear</Button>
            </div>
          )}
        </div>

        {list.loading && !list.data ? (
          <Loading label="Loading hosts…" />
        ) : list.error && !list.data ? (
          <ErrorState message={list.error} onRetry={list.reload} />
        ) : hosts.length === 0 ? (
          <EmptyState title="No hosts match" hint="Adjust the search or filters, or add a host." />
        ) : (
          <>
            <HostTable hosts={hosts} selected={selected} onToggle={toggle} onToggleAll={toggleAll} onView={setViewing} onEdit={setEditing} onDelete={setDeleting} />
            <Pagination page={list.data!.page} pages={list.data!.pages} total={list.data!.total} pageSize={PAGE_SIZE} onPage={setPage} />
          </>
        )}
      </Panel>

      {editing && meta.data && (
        <Modal open onOpenChange={(o) => !o && setEditing(null)} title={editing === "new" ? "Add host" : `Edit ${editing.hostname}`} wide>
          <HostForm initial={editing === "new" ? undefined : editing} meta={meta.data} onSubmit={save} onCancel={() => setEditing(null)} />
        </Modal>
      )}

      {viewing && (
        <Modal open onOpenChange={(o) => !o && setViewing(null)} title={viewing.hostname} description="Logical host identity (not a physical endpoint)">
          <dl className="grid grid-cols-[8rem_1fr] gap-y-2 text-sm">
            {(
              [
                ["ID", viewing.id],
                ["IPv4", viewing.ip_address],
                ["MAC", viewing.mac_address],
                ["Operating system", viewing.operating_system],
                ["Category", viewing.category],
                ["Traffic profile", viewing.traffic_profile],
                ["Created", formatDateTime(viewing.created_at)],
              ] as [string, string][]
            ).map(([k, val]) => (
              <div key={k} className="contents">
                <dt className="text-muted">{k}</dt>
                <dd className="num break-all">{val}</dd>
              </div>
            ))}
            <dt className="text-muted">Status</dt>
            <dd>
              <StatusBadge status={viewing.status} />
            </dd>
          </dl>
        </Modal>
      )}

      <ConfirmDialog
        open={!!deleting}
        onOpenChange={(o) => !o && setDeleting(null)}
        title="Delete host?"
        description={deleting ? `${deleting.hostname} (${deleting.ip_address}) will be removed from the simulated inventory.` : undefined}
        confirmLabel="Delete"
        destructive
        busy={busy}
        onConfirm={remove}
      />
    </>
  );
}
