import { Info, ShieldAlert } from "lucide-react";

import { cn } from "@/lib/utils";

export function Notice({ tone = "info", title, children, className }: { tone?: "info" | "warn"; title?: string; children: React.ReactNode; className?: string }) {
  const Icon = tone === "warn" ? ShieldAlert : Info;
  return (
    <div
      className={cn(
        "flex gap-3 rounded-lg border p-3 text-sm",
        tone === "warn" ? "border-warn/40 bg-warn/5" : "border-line bg-panel-2",
        className,
      )}
    >
      <Icon className={cn("mt-0.5 h-4 w-4 shrink-0", tone === "warn" ? "text-warn" : "text-accent")} aria-hidden />
      <div className="min-w-0 text-muted">
        {title && <p className="mb-0.5 font-medium text-fg">{title}</p>}
        {children}
      </div>
    </div>
  );
}
