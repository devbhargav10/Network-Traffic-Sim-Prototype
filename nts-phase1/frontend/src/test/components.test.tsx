import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { Overview } from "@/components/dashboard/Overview";
import { DeviceForm } from "@/components/devices/DeviceForm";
import { ExperimentForm } from "@/components/experiments/ExperimentForm";
import { HostTable } from "@/components/hosts/HostTable";
import type { Host, NetworkDevice, Overview as OverviewT, Scenario } from "@/lib/types";

const overview: OverviewT = {
  source: "SIMULATED", note: "n", total_hosts: 50, active_hosts: 48, configured_devices: 2, authorized_devices: 1,
  running_experiments: 0, total_experiments: 3, total_simulated_packets: 1200, current_pps: 0, current_bps: 0, current_flows: 0,
  real_traffic_engine: false, recent_events: [], active_experiments: [], recent_completed: [],
};

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return {
    ...actual,
    api: {
      health: vi.fn(),
      analytics: { overview: vi.fn(), traffic: vi.fn() },
    },
  };
});

vi.mock("@/hooks/useAnalytics", () => ({ useAnalytics: () => ({ state: "closed", snapshot: null, points: [] }) }));

import { api } from "@/lib/api";

const host = (n: number): Host => ({
  id: `id${n}`, hostname: `NTS-HOST-00${n}`, ip_address: `192.168.250.1${n}`, mac_address: `02:4E:54:00:00:0${n}`,
  operating_system: "Windows 11", category: "Workstation", status: "enabled", traffic_profile: "Idle",
  created_at: "2026-01-01T00:00:00Z", logical_only: true,
});

describe("Overview", () => {
  beforeEach(() => vi.clearAllMocks());

  it("renders summary cards and labels metrics as simulated", async () => {
    vi.mocked(api.analytics.overview).mockResolvedValue(overview);
    vi.mocked(api.analytics.traffic).mockResolvedValue({ source: "SIMULATED", note: "n", points: [], protocol_distribution: [], host_activity: [], timeline: [], running_experiments: 0 });
    vi.mocked(api.health).mockResolvedValue({ status: "ok", database: "ok", environment: "test", timestamp: "", version: "1", traffic_mode: "logical_simulation", real_traffic_engine: false, emergency_stop_active: false, running_simulations: 0, lab_subnet: "x" });
    render(<Overview />);
    expect(screen.getByRole("status")).toHaveTextContent(/loading/i);
    expect(await screen.findByText("Simulated hosts")).toBeInTheDocument();
    expect(screen.getAllByTestId("stat-card")).toHaveLength(8);
    expect(screen.getAllByText("SIMULATED").length).toBeGreaterThan(2);
    expect(screen.getByText(/No real network traffic is generated/)).toBeInTheDocument();
  });

  it("shows an error state with retry", async () => {
    vi.mocked(api.analytics.overview).mockRejectedValue(new Error("Cannot reach the NTS backend"));
    vi.mocked(api.analytics.traffic).mockRejectedValue(new Error("x"));
    vi.mocked(api.health).mockRejectedValue(new Error("x"));
    render(<Overview />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Cannot reach the NTS backend");
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });
});

describe("HostTable", () => {
  it("renders rows and supports selection", async () => {
    const onToggle = vi.fn();
    render(<HostTable hosts={[host(1), host(2)]} selected={new Set()} onToggle={onToggle} onToggleAll={vi.fn()} onView={vi.fn()} onEdit={vi.fn()} onDelete={vi.fn()} />);
    expect(screen.getByText("NTS-HOST-001")).toBeInTheDocument();
    expect(screen.getAllByRole("row")).toHaveLength(3);
    await userEvent.click(screen.getByLabelText("Select NTS-HOST-002"));
    expect(onToggle).toHaveBeenCalledWith("id2");
  });
});

describe("DeviceForm IP validation", () => {
  async function submitWith(ip: string) {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<DeviceForm onSubmit={onSubmit} onCancel={vi.fn()} />);
    await userEvent.type(screen.getByLabelText("Device name"), "Core");
    await userEvent.type(screen.getByLabelText("Device IP address"), ip);
    await userEvent.click(screen.getByRole("button", { name: "Add device" }));
    return onSubmit;
  }

  it("accepts a private lab IP", async () => {
    const onSubmit = await submitWith("10.66.1.1");
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1));
    expect(onSubmit.mock.calls[0][0].ip_address).toBe("10.66.1.1");
  });

  it.each([["8.8.8.8", /private/], ["224.0.0.1", /Multicast/], ["10.0.0.0/24", /CIDR/]])("rejects %s without submitting", async (ip, msg) => {
    const onSubmit = await submitWith(ip);
    expect(await screen.findByRole("alert")).toHaveTextContent(msg);
    expect(onSubmit).not.toHaveBeenCalled();
  });
});

describe("ExperimentForm", () => {
  const scenario: Scenario = {
    id: "icmp-activity", name: "ICMP Activity", description: "", protocol: "ICMP", default_config: { source_host_count: 5, rate_pps: 2 },
    config_schema: [
      { key: "source_host_count", label: "Source hosts", type: "int", min: 1, max: 50, default: 5, unit: "hosts", help: "" },
      { key: "rate_pps", label: "Rate", type: "int", min: 1, max: 20, default: 2, unit: "pkt/s", help: "" },
    ],
    max_duration_seconds: 300, safety_classification: "benign-bounded", requires_service_target: null, enabled: true, phase1_mode: "logical_simulation",
  };
  const device: NetworkDevice = {
    id: "d1", name: "Lab", ip_address: "10.66.1.1", device_type: "server", network_interface: null, description: "", lab_subnet: null, role: "",
    authorization_status: "authorized", authorized_at: "2026-01-01T00:00:00Z", authorized_by: "admin", revoked_at: null,
    is_default_destination: true, created_at: "", updated_at: "", note: "",
  };

  it("creates an experiment with selections, and disables High intensity", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<ExperimentForm scenarios={[scenario]} hosts={[host(1), host(2)]} devices={[device]} onSubmit={onSubmit} onCancel={vi.fn()} />);
    expect(screen.getByRole("option", { name: /^High/ })).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Experiment name"), "Baseline");
    await userEvent.selectOptions(screen.getByLabelText("Scenario"), "icmp-activity");
    await userEvent.click(screen.getByRole("checkbox", { name: /NTS-HOST-001/ }));
    await userEvent.click(screen.getByRole("button", { name: "Create experiment" }));
    await waitFor(() => expect(onSubmit).toHaveBeenCalled());
    const v = onSubmit.mock.calls[0][0];
    expect(v).toMatchObject({ name: "Baseline", scenario_id: "icmp-activity", device_id: "d1", intensity: "low", host_ids: ["id1"] });
  });

  it("blocks duration above the scenario maximum", async () => {
    const onSubmit = vi.fn();
    render(<ExperimentForm scenarios={[scenario]} hosts={[host(1)]} devices={[device]} onSubmit={onSubmit} onCancel={vi.fn()} />);
    await userEvent.type(screen.getByLabelText("Experiment name"), "x");
    await userEvent.selectOptions(screen.getByLabelText("Scenario"), "icmp-activity");
    const d = screen.getByLabelText(/Duration/);
    await userEvent.clear(d);
    await userEvent.type(d, "9999");
    await userEvent.click(screen.getByRole("button", { name: "Create experiment" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/may not exceed 300/);
    expect(onSubmit).not.toHaveBeenCalled();
  });
});
