import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatNumber(n: number): string {
  return new Intl.NumberFormat("en-US").format(Math.round(n));
}

export function formatCompact(n: number): string {
  return new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 }).format(n);
}

export function formatBits(bps: number): string {
  const units = ["bps", "Kbps", "Mbps", "Gbps"];
  let v = bps;
  let i = 0;
  while (v >= 1000 && i < units.length - 1) {
    v /= 1000;
    i++;
  }
  return `${v < 10 && i > 0 ? v.toFixed(2) : v < 100 && i > 0 ? v.toFixed(1) : Math.round(v)} ${units[i]}`;
}

export function formatBytes(b: number): string {
  const units = ["B", "KB", "MB", "GB"];
  let v = b;
  let i = 0;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i++;
  }
  return `${i === 0 ? Math.round(v) : v.toFixed(1)} ${units[i]}`;
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  // Backend SQLite timestamps may lack a zone designator; they are UTC.
  const normalized = /[zZ]|[+-]\d{2}:?\d{2}$/.test(iso) ? iso : `${iso}Z`;
  const d = new Date(normalized);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString(undefined, { month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function formatTime(iso: string): string {
  const normalized = /[zZ]|[+-]\d{2}:?\d{2}$/.test(iso) ? iso : `${iso}Z`;
  return new Date(normalized).toLocaleTimeString(undefined, { hour12: false });
}

export function formatDuration(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return s ? `${m}m ${s}s` : `${m}m`;
}

/**
 * Client-side mirror of the backend destination rule (the backend remains authoritative):
 * a single private RFC1918 IPv4 unicast address.
 */
export function validateLabIPv4(value: string): string | null {
  const raw = value.trim();
  if (!raw) return "IP address is required";
  if (raw.includes("/")) return "CIDR ranges are not allowed; enter a single IPv4 address";
  const m = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/.exec(raw);
  if (!m) return "Not a valid IPv4 address";
  const o = m.slice(1).map(Number);
  if (o.some((n, i) => n > 255 || String(n) !== m[i + 1])) return "Not a valid IPv4 address";
  const [a, b] = o;
  if (o.every((n) => n === 255)) return "Broadcast addresses are not allowed";
  if (o.every((n) => n === 0)) return "Unspecified address (0.0.0.0) is not allowed";
  if (a >= 224 && a <= 239) return "Multicast addresses are not allowed";
  if (a === 127) return "Loopback addresses are not allowed";
  if (a === 169 && b === 254) return "Link-local addresses are not allowed";
  const isPrivate = a === 10 || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168);
  if (!isPrivate) return "Only private lab addresses (10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16) are allowed";
  return null;
}

export function validateMac(value: string): string | null {
  if (!/^[0-9A-Fa-f]{2}([:-])(?:[0-9A-Fa-f]{2}\1){4}[0-9A-Fa-f]{2}$/.test(value.trim())) {
    return "Invalid MAC address (expected AA:BB:CC:DD:EE:FF)";
  }
  if (parseInt(value.trim().slice(0, 2), 16) & 1) return "Multicast MAC addresses are not allowed";
  return null;
}

export const DEVICE_TYPE_LABELS: Record<string, string> = {
  router: "Router",
  l2_switch: "Layer 2 switch",
  l3_switch: "Layer 3 switch",
  firewall: "Firewall",
  server: "Server",
  sna_sensor: "SNA sensor",
  other: "Other",
};
