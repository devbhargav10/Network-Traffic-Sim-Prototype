import { cn } from "@/lib/utils";

const tones = {
  neutral: "border-line bg-panel-2 text-muted",
  accent: "border-accent/40 bg-accent/10 text-accent",
  ok: "border-ok/40 bg-ok/10 text-ok",
  warn: "border-warn/40 bg-warn/10 text-warn",
  danger: "border-danger/40 bg-danger/10 text-danger",
} as const;

export type Tone = keyof typeof tones;

export function Badge({ tone = "neutral", className, children }: { tone?: Tone; className?: string; children: React.ReactNode }) {
  return (
    <span className={cn("inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[11px] font-medium leading-none", tones[tone], className)}>
      {children}
    </span>
  );
}

const statusTone: Record<string, Tone> = {
  enabled: "ok",
  disabled: "neutral",
  authorized: "ok",
  unauthorized: "warn",
  revoked: "danger",
  draft: "neutral",
  configured: "warn",
  ready: "accent",
  simulated: "accent",
  completed: "ok",
  cancelled: "danger",
};

export function StatusBadge({ status }: { status: string }) {
  const label = status === "simulated" ? "simulated · running" : status;
  return <Badge tone={statusTone[status] ?? "neutral"}>{label}</Badge>;
}

/** Marks any metric that is not a real network measurement. */
export function SimulatedBadge({ label = "SIMULATED" }: { label?: string }) {
  return <Badge tone="warn" className="font-mono tracking-wider">{label}</Badge>;
}
