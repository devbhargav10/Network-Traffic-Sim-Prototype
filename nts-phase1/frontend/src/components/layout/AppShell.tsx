"use client";

import {
  Activity,
  BarChart3,
  FlaskConical,
  LayoutDashboard,
  Menu,
  Network,
  OctagonX,
  Server,
  Settings,
  ShieldCheck,
  User,
  Workflow,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { useAsync } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/hosts", label: "Hosts", icon: Server },
  { href: "/devices", label: "Network Devices", icon: Network },
  { href: "/scenarios", label: "Scenarios", icon: Workflow },
  { href: "/experiments", label: "Experiments", icon: FlaskConical },
  { href: "/analytics", label: "Traffic Analytics", icon: BarChart3 },
  { href: "/settings", label: "Settings", icon: Settings },
];

function BackendStatus() {
  const { data, error, loading } = useAsync(() => api.health(), [], 5000);
  const ok = !!data && data.status === "ok" && !error;
  return (
    <div className="flex items-center gap-2 text-xs" title={error ?? "Backend health"}>
      <span
        className={cn("h-2 w-2 rounded-full", loading && !data ? "bg-muted" : ok ? "bg-ok" : "bg-danger")}
        aria-hidden
      />
      <span className="hidden text-muted sm:inline">Backend</span>
      <span className={cn("font-medium", ok ? "text-ok" : loading && !data ? "text-muted" : "text-danger")}>
        {loading && !data ? "Connecting" : ok ? "Online" : "Offline"}
      </span>
    </div>
  );
}

function ExperimentStatus() {
  const { data } = useAsync(() => api.health(), [], 3000);
  if (!data) return null;
  if (data.emergency_stop_active) {
    return <span className="rounded border border-danger/50 bg-danger/10 px-2 py-0.5 text-xs font-medium text-danger">E-STOP ACTIVE</span>;
  }
  const n = data.running_simulations;
  return (
    <div className="flex items-center gap-2 text-xs">
      <Activity className={cn("h-3.5 w-3.5", n ? "text-accent" : "text-muted")} aria-hidden />
      <span className={n ? "text-fg" : "text-muted"}>{n ? `${n} simulation${n > 1 ? "s" : ""} running` : "No experiment running"}</span>
    </div>
  );
}

function EmergencyStop() {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const { data, reload } = useAsync(() => api.health(), [], 3000);
  const active = data?.emergency_stop_active;

  async function act() {
    setBusy(true);
    try {
      if (active) {
        await api.resetEmergencyStop();
        toast.success("Emergency stop cleared");
      } else {
        const r = await api.emergencyStop();
        toast.warning(`Emergency stop: ${r.stopped} simulation(s) halted`);
      }
      setOpen(false);
      reload();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Button size="sm" variant={active ? "secondary" : "outlineDanger"} onClick={() => setOpen(true)}>
        <OctagonX className="h-3.5 w-3.5" aria-hidden />
        <span className="hidden md:inline">{active ? "Clear E-STOP" : "Emergency stop"}</span>
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={setOpen}
        title={active ? "Clear emergency stop?" : "Emergency stop"}
        description={
          active
            ? "New simulations will be allowed to start again."
            : "Immediately halts every running simulation and blocks new starts until cleared."
        }
        confirmLabel={active ? "Clear" : "Stop everything"}
        destructive={!active}
        busy={busy}
        onConfirm={act}
      />
    </>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);

  const nav = (
    <nav aria-label="Main" className="flex flex-col gap-0.5 p-3">
      {NAV.map(({ href, label, icon: Icon }) => {
        const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            onClick={() => setOpen(false)}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex items-center gap-3 rounded px-3 py-2 text-sm transition-colors",
              active ? "bg-accent/10 text-accent" : "text-muted hover:bg-line/50 hover:text-fg",
            )}
          >
            <Icon className="h-4 w-4" aria-hidden />
            {label}
          </Link>
        );
      })}
    </nav>
  );

  return (
    <div className="min-h-screen bg-bg">
      <header className="fixed inset-x-0 top-0 z-30 flex h-14 items-center gap-3 border-b border-line bg-panel/95 px-3 backdrop-blur md:px-4">
        <Button variant="ghost" size="icon" className="md:hidden" aria-label="Toggle navigation" onClick={() => setOpen((o) => !o)}>
          {open ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
        </Button>
        <Link href="/" className="flex items-center gap-2.5">
          <span className="flex h-7 w-7 items-center justify-center rounded border border-accent/50 bg-accent/10">
            <ShieldCheck className="h-4 w-4 text-accent" aria-hidden />
          </span>
          <span className="leading-tight">
            <span className="block text-sm font-semibold tracking-tight">Network Traffic Simulator</span>
            <span className="block text-[10px] uppercase tracking-[0.14em] text-muted">NTS · Lab · Phase 1</span>
          </span>
        </Link>
        <div className="ml-auto flex items-center gap-4">
          <div className="hidden lg:block">
            <ExperimentStatus />
          </div>
          <BackendStatus />
          <EmergencyStop />
          <div className="flex h-8 w-8 items-center justify-center rounded-full border border-line bg-panel-2" title="Administrator (placeholder)">
            <User className="h-4 w-4 text-muted" aria-hidden />
          </div>
        </div>
      </header>

      <aside
        className={cn(
          "fixed bottom-0 left-0 top-14 z-20 w-56 overflow-y-auto border-r border-line bg-panel transition-transform md:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full",
        )}
      >
        {nav}
        <div className="mx-3 mt-2 rounded border border-line bg-panel-2 p-3 text-[11px] leading-relaxed text-muted">
          <p className="mb-1 font-semibold uppercase tracking-wide text-warn">Logical simulation</p>
          Phase 1 never sends packets on the network. All metrics are simulated.
        </div>
      </aside>
      {open && <button aria-label="Close navigation" className="fixed inset-0 z-10 bg-black/50 md:hidden" onClick={() => setOpen(false)} />}

      <main className="px-4 pb-10 pt-[4.5rem] md:ml-56 md:px-6">{children}</main>
    </div>
  );
}
