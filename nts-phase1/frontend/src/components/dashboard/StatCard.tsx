import type { LucideIcon } from "lucide-react";

import { SimulatedBadge } from "@/components/ui/badge";

export function StatCard({
  label,
  value,
  icon: Icon,
  hint,
  simulated,
}: {
  label: string;
  value: string;
  icon: LucideIcon;
  hint?: string;
  simulated?: boolean;
}) {
  return (
    <div className="rounded-lg border border-line bg-panel p-4" data-testid="stat-card">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium uppercase tracking-wide text-muted">{label}</span>
        <Icon className="h-4 w-4 text-muted" aria-hidden />
      </div>
      <div className="num mt-2 text-2xl font-medium tracking-tight">{value}</div>
      <div className="mt-1 flex min-h-[18px] items-center gap-2 text-xs text-muted">
        {simulated && <SimulatedBadge />}
        {hint && <span>{hint}</span>}
      </div>
    </div>
  );
}
