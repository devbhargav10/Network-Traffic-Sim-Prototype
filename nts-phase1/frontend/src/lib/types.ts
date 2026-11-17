export type HostStatus = "enabled" | "disabled";

export interface Host {
  id: string;
  hostname: string;
  ip_address: string;
  mac_address: string;
  operating_system: string;
  category: string;
  status: HostStatus;
  traffic_profile: string;
  created_at: string;
  logical_only: boolean;
}

export type HostInput = Omit<Host, "id" | "created_at" | "logical_only">;

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface HostMeta {
  operating_systems: string[];
  categories: string[];
  traffic_profiles: string[];
}

export type DeviceType = "router" | "l2_switch" | "l3_switch" | "firewall" | "server" | "sna_sensor" | "other";
export type AuthStatus = "unauthorized" | "authorized" | "revoked";

export interface NetworkDevice {
  id: string;
  name: string;
  ip_address: string;
  device_type: DeviceType;
  network_interface: string | null;
  description: string;
  lab_subnet: string | null;
  role: string;
  authorization_status: AuthStatus;
  authorized_at: string | null;
  authorized_by: string | null;
  revoked_at: string | null;
  is_default_destination: boolean;
  created_at: string;
  updated_at: string;
  note: string;
}

export interface DeviceInput {
  name: string;
  ip_address: string;
  device_type: DeviceType;
  network_interface: string | null;
  description: string;
  lab_subnet: string | null;
  role: string;
}

export interface ConfigField {
  key: string;
  label: string;
  type: string;
  min: number;
  max: number;
  default: number;
  unit: string;
  help: string;
}

export interface Scenario {
  id: string;
  name: string;
  description: string;
  protocol: string;
  default_config: Record<string, number>;
  config_schema: ConfigField[];
  max_duration_seconds: number;
  safety_classification: string;
  requires_service_target: string | null;
  enabled: boolean;
  phase1_mode: string;
}

export type ExperimentStatus = "draft" | "configured" | "ready" | "simulated" | "completed" | "cancelled";
export type Intensity = "low" | "medium" | "high";

export interface Experiment {
  id: string;
  name: string;
  description: string;
  scenario_id: string | null;
  scenario_name: string | null;
  scenario_config: Record<string, number>;
  host_ids: string[];
  host_count: number;
  device_id: string | null;
  device_name: string | null;
  device_ip: string | null;
  duration_seconds: number;
  intensity: Intensity;
  notes: string;
  status: ExperimentStatus;
  mode: string;
  real_traffic_generated: boolean;
  sna_telemetry_observed: boolean;
  readiness_issues: string[];
  simulated_packets: number;
  simulated_bytes: number;
  stop_reason: string | null;
  elapsed_seconds: number;
  progress: number;
  created_at: string;
  updated_at: string;
  started_at: string | null;
  ended_at: string | null;
}

export interface ExperimentInput {
  name: string;
  description: string;
  scenario_id: string | null;
  scenario_config: Record<string, number>;
  host_ids: string[];
  device_id: string | null;
  duration_seconds: number;
  intensity: Intensity;
  notes: string;
}

export interface Health {
  status: string;
  database: string;
  environment: string;
  timestamp: string;
  version: string;
  traffic_mode: string;
  real_traffic_engine: boolean;
  emergency_stop_active: boolean;
  running_simulations: number;
  lab_subnet: string;
}

export interface SystemEvent {
  id: number;
  timestamp: string;
  event_type: string;
  message: string;
}

export interface ExperimentBrief {
  id: string;
  name: string;
  scenario_id: string | null;
  status: string;
  duration_seconds: number;
  simulated_packets: number;
  started_at: string | null;
  ended_at: string | null;
}

export interface Overview {
  source: string;
  note: string;
  total_hosts: number;
  active_hosts: number;
  configured_devices: number;
  authorized_devices: number;
  running_experiments: number;
  total_experiments: number;
  total_simulated_packets: number;
  current_pps: number;
  current_bps: number;
  current_flows: number;
  real_traffic_engine: boolean;
  recent_events: SystemEvent[];
  active_experiments: ExperimentBrief[];
  recent_completed: ExperimentBrief[];
}

export interface TrafficPoint {
  t: string;
  pps: number;
  bps: number;
  flows: number;
}

export interface ProtocolShare {
  protocol: string;
  packets: number;
}

export interface HostActivity {
  hostname: string;
  packets: number;
  bytes: number;
}

export interface TimelineEntry {
  id: string;
  name: string;
  scenario_id: string | null;
  status: string;
  started_at: string | null;
  ended_at: string | null;
  duration_seconds: number;
}

export interface TrafficAnalytics {
  source: string;
  note: string;
  points: TrafficPoint[];
  protocol_distribution: ProtocolShare[];
  host_activity: HostActivity[];
  timeline: TimelineEntry[];
  running_experiments: number;
}

export interface LiveSnapshot {
  type: "snapshot";
  source: string;
  note: string;
  timestamp: string;
  pps: number;
  bps: number;
  flows: number;
  running_experiments: number;
  active: { id: string; name: string; scenario_id: string; progress: number; pps: number; packets: number }[];
  emergency_stop_active: boolean;
  real_traffic_engine: boolean;
  protocol_distribution: ProtocolShare[];
  host_activity: HostActivity[];
}
