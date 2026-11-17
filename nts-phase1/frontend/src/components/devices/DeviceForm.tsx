"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { Notice } from "@/components/ui/notice";
import { ApiError } from "@/lib/api";
import type { DeviceInput, DeviceType, NetworkDevice } from "@/lib/types";
import { DEVICE_TYPE_LABELS, validateLabIPv4 } from "@/lib/utils";

type Errors = Partial<Record<keyof DeviceInput, string>>;

export function validateDevice(v: DeviceInput): Errors {
  const e: Errors = {};
  if (!v.name.trim()) e.name = "Device name is required";
  const ip = validateLabIPv4(v.ip_address);
  if (ip) e.ip_address = ip;
  if (v.lab_subnet && !/^\d{1,3}(\.\d{1,3}){3}\/\d{1,2}$/.test(v.lab_subnet.trim())) e.lab_subnet = "Use CIDR notation, e.g. 10.66.1.0/24";
  return e;
}

export function DeviceForm({
  initial,
  onSubmit,
  onCancel,
}: {
  initial?: NetworkDevice;
  onSubmit: (v: DeviceInput) => Promise<void>;
  onCancel: () => void;
}) {
  const [v, setV] = useState<DeviceInput>({
    name: initial?.name ?? "",
    ip_address: initial?.ip_address ?? "",
    device_type: initial?.device_type ?? "router",
    network_interface: initial?.network_interface ?? "",
    description: initial?.description ?? "",
    lab_subnet: initial?.lab_subnet ?? "",
    role: initial?.role ?? "",
  });
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = <K extends keyof DeviceInput>(k: K, val: DeviceInput[K]) => setV((p) => ({ ...p, [k]: val }));

  async function submit(ev: React.FormEvent) {
    ev.preventDefault();
    const errs = validateDevice(v);
    setErrors(errs);
    setFormError(null);
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      await onSubmit({
        ...v,
        name: v.name.trim(),
        ip_address: v.ip_address.trim(),
        network_interface: v.network_interface?.trim() || null,
        lab_subnet: v.lab_subnet?.trim() || null,
      });
    } catch (e) {
      if (e instanceof ApiError) {
        setErrors(e.fieldErrors as Errors);
        setFormError(Object.keys(e.fieldErrors).length ? null : e.message);
      } else setFormError("Unexpected error");
    } finally {
      setBusy(false);
    }
  }

  const ipChanged = initial && initial.authorization_status === "authorized" && v.ip_address.trim() !== initial.ip_address;

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <Notice title="Entering an IP does not scan or contact the device">
        An IP address alone does not prove that traffic will traverse the monitored network. New devices are saved as <strong className="text-fg">unauthorized</strong>;
        authorization is a separate, explicit step.
      </Notice>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Device name" htmlFor="d-name" error={errors.name}>
          <Input id="d-name" value={v.name} onChange={(e) => set("name", e.target.value)} placeholder="Lab core switch" />
        </Field>
        <Field label="Device IP address" htmlFor="d-ip" error={errors.ip_address} hint="Single private IPv4 address, e.g. 10.66.1.1">
          <Input id="d-ip" value={v.ip_address} onChange={(e) => set("ip_address", e.target.value)} placeholder="10.66.1.1" className="num" inputMode="decimal" />
        </Field>
        <Field label="Device type" htmlFor="d-type">
          <Select id="d-type" value={v.device_type} onChange={(e) => set("device_type", e.target.value as DeviceType)}>
            {Object.entries(DEVICE_TYPE_LABELS).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Device role" htmlFor="d-role" error={errors.role}>
          <Input id="d-role" value={v.role} onChange={(e) => set("role", e.target.value)} placeholder="Experiment destination" />
        </Field>
        <Field label="Lab subnet (optional)" htmlFor="d-subnet" error={errors.lab_subnet} hint="Device IP must fall inside it if given">
          <Input id="d-subnet" value={v.lab_subnet ?? ""} onChange={(e) => set("lab_subnet", e.target.value)} placeholder="10.66.1.0/24" className="num" />
        </Field>
        <Field label="Network interface (optional)" htmlFor="d-iface" error={errors.network_interface}>
          <Input id="d-iface" value={v.network_interface ?? ""} onChange={(e) => set("network_interface", e.target.value)} placeholder="Ethernet 2" />
        </Field>
      </div>
      <Field label="Description" htmlFor="d-desc" error={errors.description}>
        <Textarea id="d-desc" value={v.description} onChange={(e) => set("description", e.target.value)} />
      </Field>
      {ipChanged && (
        <Notice tone="warn" title="Authorization will be reset">
          Changing the IP address of an authorized device revokes its authorization. You will need to re-authorize the new address.
        </Notice>
      )}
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
          {busy ? "Saving…" : initial ? "Save changes" : "Add device"}
        </Button>
      </div>
    </form>
  );
}
