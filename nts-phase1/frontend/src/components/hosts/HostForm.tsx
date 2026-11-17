"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Field, Input, Select } from "@/components/ui/input";
import { ApiError } from "@/lib/api";
import type { Host, HostInput, HostMeta } from "@/lib/types";
import { validateLabIPv4, validateMac } from "@/lib/utils";

type Errors = Partial<Record<keyof HostInput, string>>;

export function validateHost(v: HostInput): Errors {
  const e: Errors = {};
  if (!/^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$/.test(v.hostname.trim())) e.hostname = "Letters, digits and hyphens only (max 63)";
  const ip = validateLabIPv4(v.ip_address);
  if (ip) e.ip_address = ip;
  const mac = validateMac(v.mac_address);
  if (mac) e.mac_address = mac;
  return e;
}

export function HostForm({
  initial,
  meta,
  onSubmit,
  onCancel,
}: {
  initial?: Host;
  meta: HostMeta;
  onSubmit: (v: HostInput) => Promise<void>;
  onCancel: () => void;
}) {
  const [v, setV] = useState<HostInput>({
    hostname: initial?.hostname ?? "",
    ip_address: initial?.ip_address ?? "",
    mac_address: initial?.mac_address ?? "",
    operating_system: initial?.operating_system ?? meta.operating_systems[0] ?? "",
    category: initial?.category ?? meta.categories[0] ?? "",
    status: initial?.status ?? "enabled",
    traffic_profile: initial?.traffic_profile ?? meta.traffic_profiles[0] ?? "",
  });
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = <K extends keyof HostInput>(k: K, val: HostInput[K]) => setV((p) => ({ ...p, [k]: val }));

  async function submit(ev: React.FormEvent) {
    ev.preventDefault();
    const errs = validateHost(v);
    setErrors(errs);
    setFormError(null);
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      await onSubmit({ ...v, hostname: v.hostname.trim(), ip_address: v.ip_address.trim(), mac_address: v.mac_address.trim() });
    } catch (e) {
      if (e instanceof ApiError) {
        setErrors(e.fieldErrors as Errors);
        setFormError(Object.keys(e.fieldErrors).length ? null : e.message);
      } else setFormError("Unexpected error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <p className="rounded border border-line bg-panel-2 p-2.5 text-xs text-muted">
        Hosts are <strong className="text-fg">logical identities</strong>. This machine does not own the IP address and no endpoint is created.
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Hostname" htmlFor="h-name" error={errors.hostname}>
          <Input id="h-name" value={v.hostname} onChange={(e) => set("hostname", e.target.value)} placeholder="NTS-HOST-051" />
        </Field>
        <Field label="IPv4 address" htmlFor="h-ip" error={errors.ip_address}>
          <Input id="h-ip" value={v.ip_address} onChange={(e) => set("ip_address", e.target.value)} placeholder="192.168.250.61" className="num" />
        </Field>
        <Field label="MAC address" htmlFor="h-mac" error={errors.mac_address}>
          <Input id="h-mac" value={v.mac_address} onChange={(e) => set("mac_address", e.target.value)} placeholder="02:4E:54:00:00:33" className="num" />
        </Field>
        <Field label="Operating system" htmlFor="h-os">
          <Select id="h-os" value={v.operating_system} onChange={(e) => set("operating_system", e.target.value)}>
            {meta.operating_systems.map((o) => (
              <option key={o}>{o}</option>
            ))}
          </Select>
        </Field>
        <Field label="Category" htmlFor="h-cat">
          <Select id="h-cat" value={v.category} onChange={(e) => set("category", e.target.value)}>
            {meta.categories.map((o) => (
              <option key={o}>{o}</option>
            ))}
          </Select>
        </Field>
        <Field label="Traffic profile" htmlFor="h-prof">
          <Select id="h-prof" value={v.traffic_profile} onChange={(e) => set("traffic_profile", e.target.value)}>
            {meta.traffic_profiles.map((o) => (
              <option key={o}>{o}</option>
            ))}
          </Select>
        </Field>
        <Field label="Status" htmlFor="h-status">
          <Select id="h-status" value={v.status} onChange={(e) => set("status", e.target.value as HostInput["status"])}>
            <option value="enabled">enabled</option>
            <option value="disabled">disabled</option>
          </Select>
        </Field>
      </div>
      {formError && (
        <p role="alert" className="text-sm text-danger">
          {formError}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <Button variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" disabled={busy}>
          {busy ? "Saving…" : initial ? "Save changes" : "Add host"}
        </Button>
      </div>
    </form>
  );
}
