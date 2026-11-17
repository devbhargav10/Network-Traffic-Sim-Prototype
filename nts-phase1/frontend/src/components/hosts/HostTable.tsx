"use client";

import { Eye, Pencil, Trash2 } from "lucide-react";

import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import type { Host } from "@/lib/types";

export function HostTable({
  hosts,
  selected,
  onToggle,
  onToggleAll,
  onView,
  onEdit,
  onDelete,
}: {
  hosts: Host[];
  selected: Set<string>;
  onToggle: (id: string) => void;
  onToggleAll: (all: boolean) => void;
  onView: (h: Host) => void;
  onEdit: (h: Host) => void;
  onDelete: (h: Host) => void;
}) {
  const allSelected = hosts.length > 0 && hosts.every((h) => selected.has(h.id));
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[860px] text-left text-sm" data-testid="host-table">
        <thead>
          <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
            <th className="w-10 px-4 py-2.5">
              <Checkbox aria-label="Select all hosts on page" checked={allSelected} onChange={(e) => onToggleAll(e.target.checked)} />
            </th>
            <th className="px-2 py-2.5 font-medium">Hostname</th>
            <th className="px-2 py-2.5 font-medium">IPv4</th>
            <th className="px-2 py-2.5 font-medium">MAC</th>
            <th className="px-2 py-2.5 font-medium">OS</th>
            <th className="px-2 py-2.5 font-medium">Category</th>
            <th className="px-2 py-2.5 font-medium">Profile</th>
            <th className="px-2 py-2.5 font-medium">Status</th>
            <th className="px-4 py-2.5 text-right font-medium">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {hosts.map((h) => (
            <tr key={h.id} className="hover:bg-panel-2/60">
              <td className="px-4 py-2">
                <Checkbox aria-label={`Select ${h.hostname}`} checked={selected.has(h.id)} onChange={() => onToggle(h.id)} />
              </td>
              <td className="num px-2 py-2 font-medium">{h.hostname}</td>
              <td className="num px-2 py-2">{h.ip_address}</td>
              <td className="num px-2 py-2 text-muted">{h.mac_address}</td>
              <td className="px-2 py-2">{h.operating_system}</td>
              <td className="px-2 py-2 text-muted">{h.category}</td>
              <td className="px-2 py-2 text-muted">{h.traffic_profile}</td>
              <td className="px-2 py-2">
                <StatusBadge status={h.status} />
              </td>
              <td className="px-4 py-2">
                <div className="flex justify-end gap-1">
                  <Button size="icon" variant="ghost" aria-label={`View ${h.hostname}`} onClick={() => onView(h)}>
                    <Eye className="h-4 w-4" />
                  </Button>
                  <Button size="icon" variant="ghost" aria-label={`Edit ${h.hostname}`} onClick={() => onEdit(h)}>
                    <Pencil className="h-4 w-4" />
                  </Button>
                  <Button size="icon" variant="ghost" aria-label={`Delete ${h.hostname}`} onClick={() => onDelete(h)}>
                    <Trash2 className="h-4 w-4 text-danger" />
                  </Button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
