import type {
  DeviceInput,
  Experiment,
  ExperimentInput,
  Health,
  Host,
  HostInput,
  HostMeta,
  NetworkDevice,
  Overview,
  Page,
  Scenario,
  SystemEvent,
  TrafficAnalytics,
} from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

export function wsUrl(path: string): string {
  return API_URL.replace(/^http/, "ws") + path;
}

export class ApiError extends Error {
  status: number;
  code?: string;
  fieldErrors: Record<string, string>;

  constructor(message: string, status: number, code?: string, fieldErrors: Record<string, string> = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
  }
}

function parseDetail(status: number, body: unknown): ApiError {
  const b = body as { detail?: unknown; code?: string } | null;
  const detail = b?.detail;
  if (typeof detail === "string") return new ApiError(detail, status, b?.code);
  if (Array.isArray(detail)) {
    // FastAPI/Pydantic validation errors.
    const fields: Record<string, string> = {};
    const msgs: string[] = [];
    for (const d of detail as { loc?: (string | number)[]; msg?: string }[]) {
      const key = String(d.loc?.[d.loc.length - 1] ?? "");
      const msg = (d.msg ?? "Invalid value").replace(/^Value error, /, "");
      if (key && !(key in fields)) fields[key] = msg;
      msgs.push(key ? `${key}: ${msg}` : msg);
    }
    return new ApiError(msgs.join("; ") || "Validation failed", status, "validation_error", fields);
  }
  return new ApiError(`Request failed (${status})`, status);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
      cache: "no-store",
    });
  } catch {
    throw new ApiError(`Cannot reach the NTS backend at ${API_URL}. Is it running?`, 0, "network_error");
  }
  if (res.status === 204) return undefined as T;
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    /* non-JSON body */
  }
  if (!res.ok) throw parseDetail(res.status, body);
  return body as T;
}

const json = (method: string, data?: unknown): RequestInit => ({
  method,
  body: data === undefined ? undefined : JSON.stringify(data),
});

export interface HostQuery {
  page?: number;
  page_size?: number;
  search?: string;
  status?: string;
  os?: string;
}

function qs(params: Record<string, string | number | undefined>): string {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== "") u.set(k, String(v));
  const s = u.toString();
  return s ? `?${s}` : "";
}

export const api = {
  health: () => request<Health>("/api/health"),
  events: (limit = 50) => request<SystemEvent[]>(`/api/events${qs({ limit })}`),
  emergencyStop: () => request<{ stopped: number }>("/api/emergency-stop", json("POST")),
  resetEmergencyStop: () => request<{ emergency_stop_active: boolean }>("/api/emergency-stop/reset", json("POST")),

  hosts: {
    list: (q: HostQuery = {}) => request<Page<Host>>(`/api/hosts${qs({ ...q })}`),
    meta: () => request<HostMeta>("/api/hosts/meta"),
    get: (id: string) => request<Host>(`/api/hosts/${id}`),
    create: (d: HostInput) => request<Host>("/api/hosts", json("POST", d)),
    update: (id: string, d: HostInput) => request<Host>(`/api/hosts/${id}`, json("PUT", d)),
    remove: (id: string) => request<void>(`/api/hosts/${id}`, json("DELETE")),
    bulk: (ids: string[], action: "enable" | "disable") =>
      request<{ updated: number; skipped: string[]; reason: string | null }>("/api/hosts/bulk", json("POST", { ids, action })),
  },

  devices: {
    list: () => request<NetworkDevice[]>("/api/devices"),
    create: (d: DeviceInput) => request<NetworkDevice>("/api/devices", json("POST", d)),
    update: (id: string, d: DeviceInput) => request<NetworkDevice>(`/api/devices/${id}`, json("PUT", d)),
    remove: (id: string) => request<void>(`/api/devices/${id}`, json("DELETE")),
    authorize: (id: string) =>
      request<NetworkDevice>(`/api/devices/${id}/authorize`, json("POST", { confirm: true, acknowledge_path_not_verified: true })),
    revoke: (id: string) => request<NetworkDevice>(`/api/devices/${id}/revoke`, json("POST")),
    setDefault: (id: string) => request<NetworkDevice>(`/api/devices/${id}/set-default`, json("POST")),
  },

  scenarios: {
    list: () => request<Scenario[]>("/api/scenarios"),
    get: (id: string) => request<Scenario>(`/api/scenarios/${id}`),
  },

  experiments: {
    list: (q: { page?: number; page_size?: number; status?: string } = {}) =>
      request<Page<Experiment>>(`/api/experiments${qs({ ...q })}`),
    get: (id: string) => request<Experiment>(`/api/experiments/${id}`),
    create: (d: ExperimentInput) => request<Experiment>("/api/experiments", json("POST", d)),
    update: (id: string, d: ExperimentInput) => request<Experiment>(`/api/experiments/${id}`, json("PUT", d)),
    remove: (id: string) => request<void>(`/api/experiments/${id}`, json("DELETE")),
    duplicate: (id: string) => request<Experiment>(`/api/experiments/${id}/duplicate`, json("POST")),
    start: (id: string) => request<Experiment>(`/api/experiments/${id}/start`, json("POST")),
    stop: (id: string) => request<Experiment>(`/api/experiments/${id}/stop`, json("POST")),
  },

  analytics: {
    overview: () => request<Overview>("/api/analytics/overview"),
    traffic: () => request<TrafficAnalytics>("/api/analytics/traffic"),
  },
};
