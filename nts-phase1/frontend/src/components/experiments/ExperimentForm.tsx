"use client";

import { useMemo, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { Notice } from "@/components/ui/notice";
import { ApiError } from "@/lib/api";
import type { Experiment, ExperimentInput, Host, Intensity, NetworkDevice, Scenario } from "@/lib/types";
import { DEVICE_TYPE_LABELS } from "@/lib/utils";

type Errors = Partial<Record<string, string>>;

export function validateExperiment(v: ExperimentInput, scenario: Scenario | undefined): Errors {
  const e: Errors = {};
  if (!v.name.trim()) e.name = "Experiment name is required";
  if (scenario) {
    const max = scenario.max_duration_seconds;
    if (!Number.isInteger(v.duration_seconds) || v.duration_seconds < 1) e.duration_seconds = "Duration must be at least 1 second";
    else if (v.duration_seconds > max) e.duration_seconds = `Duration may not exceed ${max} seconds for ${scenario.name}`;
    for (const f of scenario.config_schema) {
      const val = v.scenario_config[f.key];
      if (val !== undefined && (!Number.isInteger(val) || val < f.min || val > f.max)) e[f.key] = `${f.min}–${f.max} ${f.unit}`.trim();
    }
  }
  return e;
}

export function ExperimentForm({
  initial,
  scenarios,
  hosts,
  devices,
  onSubmit,
  onCancel,
}: {
  initial?: Experiment;
  scenarios: Scenario[];
  hosts: Host[];
  devices: NetworkDevice[];
  onSubmit: (v: ExperimentInput) => Promise<void>;
  onCancel: () => void;
}) {
  const defaultDevice = devices.find((d) => d.is_default_destination && d.authorization_status === "authorized");
  const [v, setV] = useState<ExperimentInput>({
    name: initial?.name ?? "",
    description: initial?.description ?? "",
    scenario_id: initial?.scenario_id ?? null,
    scenario_config: initial?.scenario_config ?? {},
    host_ids: initial?.host_ids ?? [],
    device_id: initial?.device_id ?? defaultDevice?.id ?? null,
    duration_seconds: initial?.duration_seconds ?? 30,
    intensity: initial?.intensity ?? "low",
    notes: initial?.notes ?? "",
  });
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [hostFilter, setHostFilter] = useState("");

  const scenario = scenarios.find((s) => s.id === v.scenario_id);
  const device = devices.find((d) => d.id === v.device_id);
  const set = <K extends keyof ExperimentInput>(k: K, val: ExperimentInput[K]) => setV((p) => ({ ...p, [k]: val }));
  const visibleHosts = useMemo(
    () => hosts.filter((h) => !hostFilter || `${h.hostname} ${h.ip_address}`.toLowerCase().includes(hostFilter.toLowerCase())),
    [hosts, hostFilter],
  );
  const selected = new Set(v.host_ids);

  function pickScenario(id: string) {
    const s = scenarios.find((x) => x.id === id);
    setV((p) => ({
      ...p,
      scenario_id: id || null,
      scenario_config: s ? { ...s.default_config } : {},
      duration_seconds: s ? Math.min(p.duration_seconds, s.max_duration_seconds) : p.duration_seconds,
    }));
  }

  function toggleHost(id: string) {
    const n = new Set(selected);
    if (n.has(id)) n.delete(id);
    else n.add(id);
    set("host_ids", [...n]);
  }

  async function submit(ev: React.FormEvent) {
    ev.preventDefault();
    const errs = validateExperiment(v, scenario);
    setErrors(errs);
    setFormError(null);
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      await onSubmit({ ...v, name: v.name.trim() });
    } catch (e) {
      if (e instanceof ApiError) {
        setErrors(e.fieldErrors);
        setFormError(Object.keys(e.fieldErrors).length ? null : e.message);
      } else setFormError("Unexpected error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <Notice title="Logical simulation only">
        Starting an experiment runs an internal simulation. It does not generate packets on the physical network and produces no Cisco SNA telemetry.
      </Notice>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Experiment name" htmlFor="e-name" error={errors.name}>
          <Input id="e-name" value={v.name} onChange={(e) => set("name", e.target.value)} placeholder="ICMP baseline" />
        </Field>
        <Field label="Scenario" htmlFor="e-scenario" error={errors.scenario_id}>
          <Select id="e-scenario" value={v.scenario_id ?? ""} onChange={(e) => pickScenario(e.target.value)}>
            <option value="">Select a scenario…</option>
            {scenarios.filter((s) => s.enabled).map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </Select>
        </Field>
      </div>
      <Field label="Description" htmlFor="e-desc">
        <Textarea id="e-desc" value={v.description} onChange={(e) => set("description", e.target.value)} />
      </Field>

      <div className="grid gap-4 sm:grid-cols-3">
        <Field label="Authorized destination" htmlFor="e-device" error={errors.device_id}>
          <Select id="e-device" value={v.device_id ?? ""} onChange={(e) => set("device_id", e.target.value || null)}>
            <option value="">Select a device…</option>
            {devices.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} · {d.ip_address}
                {d.authorization_status !== "authorized" ? ` (${d.authorization_status})` : ""}
              </option>
            ))}
          </Select>
        </Field>
        <Field
          label={`Duration (s)${scenario ? ` · max ${scenario.max_duration_seconds}` : ""}`}
          htmlFor="e-duration"
          error={errors.duration_seconds}
        >
          <Input
            id="e-duration"
            type="number"
            min={1}
            max={scenario?.max_duration_seconds}
            value={Number.isNaN(v.duration_seconds) ? "" : v.duration_seconds}
            onChange={(e) => set("duration_seconds", e.target.value === "" ? NaN : Number(e.target.value))}
            className="num"
          />
        </Field>
        <Field label="Intensity" htmlFor="e-intensity">
          <Select id="e-intensity" value={v.intensity} onChange={(e) => set("intensity", e.target.value as Intensity)}>
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high" disabled>
              High (disabled until a reviewed, bounded traffic engine exists)
            </option>
          </Select>
        </Field>
      </div>

      {device && device.authorization_status !== "authorized" && (
        <Notice tone="warn">
          <strong className="text-fg">{device.name}</strong> is {device.authorization_status}. The experiment can be saved but cannot start until the device is
          authorized.
        </Notice>
      )}
      {device && scenario?.requires_service_target && device.device_type !== "server" && (
        <Notice tone="warn">
          {scenario.name} requires a destination of type Server (current: {DEVICE_TYPE_LABELS[device.device_type]}).
        </Notice>
      )}

      {scenario && (
        <fieldset className="rounded-lg border border-line p-3">
          <legend className="px-1 text-xs font-medium uppercase tracking-wide text-muted">Scenario settings</legend>
          <div className="grid gap-3 sm:grid-cols-3">
            {scenario.config_schema.map((f) => (
              <Field key={f.key} label={`${f.label}${f.unit ? ` (${f.unit})` : ""}`} htmlFor={`cfg-${f.key}`} error={errors[f.key]} hint={`${f.min}–${f.max}`}>
                <Input
                  id={`cfg-${f.key}`}
                  type="number"
                  min={f.min}
                  max={f.max}
                  className="num"
                  value={v.scenario_config[f.key] ?? f.default}
                  onChange={(e) => set("scenario_config", { ...v.scenario_config, [f.key]: Number(e.target.value) })}
                />
              </Field>
            ))}
          </div>
        </fieldset>
      )}

      <fieldset className="rounded-lg border border-line">
        <legend className="ml-3 px-1 text-xs font-medium uppercase tracking-wide text-muted">
          Simulated hosts <Badge tone="accent">{v.host_ids.length} selected</Badge>
        </legend>
        <div className="flex flex-wrap items-center gap-2 border-b border-line p-2">
          <Input aria-label="Filter hosts" placeholder="Filter…" className="h-8 w-48" value={hostFilter} onChange={(e) => setHostFilter(e.target.value)} />
          <Button size="sm" onClick={() => set("host_ids", [...new Set([...v.host_ids, ...visibleHosts.filter((h) => h.status === "enabled").map((h) => h.id)])])}>
            Select shown
          </Button>
          <Button size="sm" variant="ghost" onClick={() => set("host_ids", [])}>
            Clear
          </Button>
        </div>
        <ul className="grid max-h-44 gap-x-3 overflow-y-auto p-2 sm:grid-cols-2 lg:grid-cols-3">
          {visibleHosts.map((h) => (
            <li key={h.id}>
              <label className="flex cursor-pointer items-center gap-2 rounded px-1.5 py-1 text-xs hover:bg-panel-2">
                <Checkbox checked={selected.has(h.id)} onChange={() => toggleHost(h.id)} disabled={h.status !== "enabled" && !selected.has(h.id)} />
                <span className="num">{h.hostname}</span>
                <span className="num text-muted">{h.ip_address}</span>
              </label>
            </li>
          ))}
        </ul>
      </fieldset>

      <Field label="Notes" htmlFor="e-notes">
        <Textarea id="e-notes" value={v.notes} onChange={(e) => set("notes", e.target.value)} />
      </Field>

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
          {busy ? "Saving…" : initial ? "Save experiment" : "Create experiment"}
        </Button>
      </div>
    </form>
  );
}
