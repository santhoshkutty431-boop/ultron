"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  Monitor,
  Globe,
  Smartphone,
  Cloud,
  Cpu,
  Wifi,
  Key,
  Shield,
  ClipboardList,
  Activity,
  RefreshCw,
  AlertTriangle,
  CheckCircle,
  XCircle,
  Clock,
  Zap,
  Server,
  Play,
  StopCircle,
  Eye,
  Trash2,
  Plus,
} from "lucide-react";

// ─── API ─────────────────────────────────────────────────────────────────────

const API_BASE = "/api/v1/access";

async function apiFetch(path: string, options?: RequestInit) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Request failed");
  }
  return res.json();
}

// ─── Types ───────────────────────────────────────────────────────────────────

interface OverviewData {
  status: string;
  emergency_stopped: boolean;
  total_devices: number;
  connected_devices_count: number;
  healthy_devices_count: number;
  total_services: number;
  total_credentials_stored: number;
  recent_audit_count: number;
  adapters: Record<string, { adapter_type: string; is_connected: boolean; capabilities_count: number; health: Record<string, unknown> }>;
  timestamp: string;
}

interface Device {
  device_id: string;
  name: string;
  device_type: string;
  platform?: string;
  connection_status: string;
  health_status: string;
  capabilities?: Record<string, unknown>;
  last_seen?: string;
}

interface Service {
  service_id: string;
  name: string;
  provider: string;
  integration_type?: string;
  connection_status: string;
  actions?: string[];
}

interface Credential {
  credential_id: string;
  credential_type: string;
  target_id: string;
  is_active: boolean;
  expires_at?: string;
  created_at: string;
}

interface AuditRecord {
  audit_id: string;
  operation: string;
  target_id: string;
  capability: string;
  risk_level: string;
  requested_by: string;
  execution_status: string;
  duration_ms?: number;
  created_at: string;
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

const statusBadge = (status: string) => {
  const map: Record<string, string> = {
    CONNECTED: "bg-green-100 text-green-800",
    HEALTHY: "bg-green-100 text-green-800",
    DISCONNECTED: "bg-gray-100 text-gray-700",
    FAILED: "bg-red-100 text-red-800",
    SUCCESS: "bg-green-100 text-green-800",
    PENDING: "bg-yellow-100 text-yellow-800",
    REJECTED: "bg-red-100 text-red-800",
    DENIED: "bg-red-100 text-red-800",
    READ: "bg-blue-100 text-blue-800",
    WRITE: "bg-orange-100 text-orange-800",
    DESTRUCTIVE: "bg-red-100 text-red-800",
  };
  return `inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${map[status] || "bg-gray-100 text-gray-700"}`;
};

const riskIcon = (level: string) => {
  if (level === "DESTRUCTIVE") return <AlertTriangle className="w-3 h-3 text-red-500 inline mr-1" />;
  if (level === "WRITE") return <Zap className="w-3 h-3 text-orange-500 inline mr-1" />;
  return <Eye className="w-3 h-3 text-blue-500 inline mr-1" />;
};

const adapterIcon = (type: string) => {
  const icons: Record<string, React.ReactNode> = {
    DESKTOP: <Monitor className="w-5 h-5" />,
    BROWSER: <Globe className="w-5 h-5" />,
    MOBILE: <Smartphone className="w-5 h-5" />,
    CLOUD: <Cloud className="w-5 h-5" />,
    APPLICATION: <Server className="w-5 h-5" />,
    IOT: <Wifi className="w-5 h-5" />,
  };
  return icons[type?.toUpperCase()] || <Cpu className="w-5 h-5" />;
};

// ─── Tab definitions ──────────────────────────────────────────────────────────

const TABS = [
  { id: "overview", label: "Overview", icon: <Activity className="w-4 h-4" /> },
  { id: "devices", label: "Devices", icon: <Monitor className="w-4 h-4" /> },
  { id: "desktop", label: "Desktop", icon: <Monitor className="w-4 h-4" /> },
  { id: "browser", label: "Browser", icon: <Globe className="w-4 h-4" /> },
  { id: "android", label: "Android", icon: <Smartphone className="w-4 h-4" /> },
  { id: "cloud", label: "Cloud", icon: <Cloud className="w-4 h-4" /> },
  { id: "applications", label: "Applications", icon: <Server className="w-4 h-4" /> },
  { id: "iot", label: "IoT", icon: <Wifi className="w-4 h-4" /> },
  { id: "credentials", label: "Credentials", icon: <Key className="w-4 h-4" /> },
  { id: "permissions", label: "Permissions", icon: <Shield className="w-4 h-4" /> },
  { id: "audits", label: "Audit Log", icon: <ClipboardList className="w-4 h-4" /> },
  { id: "health", label: "Health", icon: <Activity className="w-4 h-4" /> },
];

// ─── Overview Tab ─────────────────────────────────────────────────────────────

function OverviewTab({ overview, onRefresh, onEmergencyStop, onResume }: {
  overview: OverviewData | null;
  onRefresh: () => void;
  onEmergencyStop: () => void;
  onResume: () => void;
}) {
  if (!overview) return <div className="p-6 text-gray-500">Loading overview...</div>;

  return (
    <div className="p-6 space-y-6">
      {/* Status Banner */}
      <div className={`flex items-center justify-between p-4 rounded-lg border ${overview.emergency_stopped ? "bg-red-50 border-red-200" : "bg-green-50 border-green-200"}`}>
        <div className="flex items-center gap-3">
          {overview.emergency_stopped
            ? <XCircle className="w-6 h-6 text-red-500" />
            : <CheckCircle className="w-6 h-6 text-green-500" />}
          <div>
            <div className="font-semibold text-gray-900">
              Universal Access Layer — {overview.status}
            </div>
            <div className="text-sm text-gray-600">
              Last updated: {new Date(overview.timestamp).toLocaleTimeString()}
            </div>
          </div>
        </div>
        <div className="flex gap-2">
          <button onClick={onRefresh} className="flex items-center gap-1 px-3 py-1.5 text-sm bg-white border rounded hover:bg-gray-50">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
          {overview.emergency_stopped ? (
            <button onClick={onResume} className="flex items-center gap-1 px-3 py-1.5 text-sm bg-green-600 text-white rounded hover:bg-green-700">
              <Play className="w-3.5 h-3.5" /> Resume
            </button>
          ) : (
            <button onClick={onEmergencyStop} className="flex items-center gap-1 px-3 py-1.5 text-sm bg-red-600 text-white rounded hover:bg-red-700">
              <StopCircle className="w-3.5 h-3.5" /> Emergency Stop
            </button>
          )}
        </div>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: "Total Devices", value: overview.total_devices, icon: <Monitor className="w-5 h-5 text-blue-500" /> },
          { label: "Connected", value: overview.connected_devices_count, icon: <CheckCircle className="w-5 h-5 text-green-500" /> },
          { label: "Services", value: overview.total_services, icon: <Server className="w-5 h-5 text-purple-500" /> },
          { label: "Credentials", value: overview.total_credentials_stored, icon: <Key className="w-5 h-5 text-orange-500" /> },
        ].map((stat) => (
          <div key={stat.label} className="bg-white border rounded-lg p-4 flex items-center gap-3">
            {stat.icon}
            <div>
              <div className="text-2xl font-bold text-gray-900">{stat.value}</div>
              <div className="text-xs text-gray-500">{stat.label}</div>
            </div>
          </div>
        ))}
      </div>

      {/* Adapter Cards */}
      <div>
        <h3 className="text-sm font-semibold text-gray-700 mb-3">Adapter Status</h3>
        <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
          {Object.entries(overview.adapters).map(([name, adp]) => (
            <div key={name} className="bg-white border rounded-lg p-4">
              <div className="flex items-center gap-2 mb-2">
                <span className="text-gray-600">{adapterIcon(name)}</span>
                <span className="font-medium text-sm text-gray-900">{name}</span>
                <span className={`ml-auto w-2 h-2 rounded-full ${adp.is_connected ? "bg-green-400" : "bg-gray-300"}`} />
              </div>
              <div className="text-xs text-gray-500">{adp.capabilities_count} capabilities</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// ─── Devices Tab ──────────────────────────────────────────────────────────────

function DevicesTab({ devices, onAutoDiscover }: { devices: Device[]; onAutoDiscover: () => void }) {
  return (
    <div className="p-6 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold text-gray-900">Registered Devices ({devices.length})</h3>
        <button onClick={onAutoDiscover} className="flex items-center gap-1 px-3 py-1.5 text-sm bg-blue-600 text-white rounded hover:bg-blue-700">
          <RefreshCw className="w-3.5 h-3.5" /> Auto-Discover
        </button>
      </div>
      <div className="bg-white border rounded-lg overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b">
            <tr>
              {["Name", "Type", "Platform", "Connection", "Health", "Last Seen"].map((h) => (
                <th key={h} className="px-4 py-2 text-left text-xs font-semibold text-gray-600">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {devices.length === 0 ? (
              <tr><td colSpan={6} className="px-4 py-6 text-center text-gray-400">No devices registered</td></tr>
            ) : (
              devices.map((d) => (
                <tr key={d.device_id} className="border-b last:border-0 hover:bg-gray-50">
                  <td className="px-4 py-2 font-medium">{d.name}</td>
                  <td className="px-4 py-2">
                    <span className="flex items-center gap-1 text-gray-600">
                      {adapterIcon(d.device_type)} {d.device_type}
                    </span>
                  </td>
                  <td className="px-4 py-2 text-gray-500">{d.platform || "—"}</td>
                  <td className="px-4 py-2"><span className={statusBadge(d.connection_status)}>{d.connection_status}</span></td>
                  <td className="px-4 py-2"><span className={statusBadge(d.health_status)}>{d.health_status}</span></td>
                  <td className="px-4 py-2 text-gray-400 text-xs">{d.last_seen ? new Date(d.last_seen).toLocaleString() : "—"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ─── Credentials Tab ──────────────────────────────────────────────────────────

function CredentialsTab({ credentials, onRevoke }: { credentials: Credential[]; onRevoke: (id: string) => void }) {
  return (
    <div className="p-6 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold text-gray-900">Stored Credentials ({credentials.length})</h3>
        <div className="flex items-center gap-2 text-xs text-gray-500 bg-yellow-50 border border-yellow-200 rounded px-2 py-1">
          <Shield className="w-3 h-3 text-yellow-600" />
          All payloads AES-256 encrypted. Zero plaintext displayed.
        </div>
      </div>
      <div className="bg-white border rounded-lg overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b">
            <tr>
              {["Type", "Target", "Active", "Expires", "Created", "Actions"].map((h) => (
                <th key={h} className="px-4 py-2 text-left text-xs font-semibold text-gray-600">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {credentials.length === 0 ? (
              <tr><td colSpan={6} className="px-4 py-6 text-center text-gray-400">No credentials stored</td></tr>
            ) : (
              credentials.map((c) => (
                <tr key={c.credential_id} className="border-b last:border-0 hover:bg-gray-50">
                  <td className="px-4 py-2 font-mono text-xs">{c.credential_type}</td>
                  <td className="px-4 py-2 text-gray-600 text-xs truncate max-w-32">{c.target_id}</td>
                  <td className="px-4 py-2">
                    <span className={statusBadge(c.is_active ? "CONNECTED" : "DISCONNECTED")}>
                      {c.is_active ? "Active" : "Revoked"}
                    </span>
                  </td>
                  <td className="px-4 py-2 text-xs text-gray-400">{c.expires_at ? new Date(c.expires_at).toLocaleDateString() : "Never"}</td>
                  <td className="px-4 py-2 text-xs text-gray-400">{new Date(c.created_at).toLocaleDateString()}</td>
                  <td className="px-4 py-2">
                    {c.is_active && (
                      <button onClick={() => onRevoke(c.credential_id)} className="text-red-500 hover:text-red-700 flex items-center gap-1 text-xs">
                        <Trash2 className="w-3 h-3" /> Revoke
                      </button>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ─── Audit Log Tab ────────────────────────────────────────────────────────────

function AuditLogTab({ audits }: { audits: AuditRecord[] }) {
  return (
    <div className="p-6 space-y-4">
      <h3 className="font-semibold text-gray-900">Execution Audit Log ({audits.length})</h3>
      <div className="bg-white border rounded-lg overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b">
            <tr>
              {["Operation", "Capability", "Risk", "Requested By", "Status", "Duration", "Time"].map((h) => (
                <th key={h} className="px-3 py-2 text-left text-xs font-semibold text-gray-600">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {audits.length === 0 ? (
              <tr><td colSpan={7} className="px-4 py-6 text-center text-gray-400">No audit records yet</td></tr>
            ) : (
              audits.map((a) => (
                <tr key={a.audit_id} className="border-b last:border-0 hover:bg-gray-50">
                  <td className="px-3 py-2 font-mono text-xs truncate max-w-40 text-gray-700">{a.operation}</td>
                  <td className="px-3 py-2 text-xs text-gray-600">{a.capability}</td>
                  <td className="px-3 py-2 text-xs">
                    {riskIcon(a.risk_level)}
                    <span className={statusBadge(a.risk_level)}>{a.risk_level}</span>
                  </td>
                  <td className="px-3 py-2 text-xs text-gray-500">{a.requested_by}</td>
                  <td className="px-3 py-2"><span className={statusBadge(a.execution_status)}>{a.execution_status}</span></td>
                  <td className="px-3 py-2 text-xs text-gray-400">{a.duration_ms ? `${a.duration_ms.toFixed(1)}ms` : "—"}</td>
                  <td className="px-3 py-2 text-xs text-gray-400">{new Date(a.created_at).toLocaleTimeString()}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ─── Health Tab ───────────────────────────────────────────────────────────────

function HealthTab({ health }: { health: Record<string, unknown> | null }) {
  if (!health) return <div className="p-6 text-gray-500">Loading health data...</div>;
  return (
    <div className="p-6 space-y-4">
      <h3 className="font-semibold text-gray-900">Adapter Health Status</h3>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {Object.entries(health).map(([adapterName, h]) => {
          const hObj = h as Record<string, unknown>;
          const isOk = hObj?.status === "healthy" || hObj?.connected === true;
          return (
            <div key={adapterName} className="bg-white border rounded-lg p-4">
              <div className="flex items-center gap-2 mb-3">
                <span className="text-gray-600">{adapterIcon(adapterName)}</span>
                <span className="font-semibold text-gray-900">{adapterName}</span>
                <span className={`ml-auto w-2.5 h-2.5 rounded-full ${isOk ? "bg-green-400" : "bg-red-400"}`} />
              </div>
              <div className="space-y-1">
                {Object.entries(hObj || {}).map(([k, v]) => (
                  <div key={k} className="flex justify-between text-xs">
                    <span className="text-gray-500 capitalize">{k.replace(/_/g, " ")}</span>
                    <span className="font-mono text-gray-700">{String(v)}</span>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ─── Permissions Tab ──────────────────────────────────────────────────────────

function PermissionsTab() {
  const policies = [
    { level: "READ", color: "blue", description: "Execute immediately. No approval required. Fully audited.", examples: "list_files, read_file, get_device_state, navigate, get_metrics" },
    { level: "WRITE", color: "orange", description: "Execute with audit log. Owner authorization recommended.", examples: "write_file, fill_form, click_element, set_device_state, restart_container" },
    { level: "DESTRUCTIVE", color: "red", description: "Requires Guardian Section 20 approval_id OR is_owner_authorized=True.", examples: "delete_file, package_install, deploy_service, stop_service, emergency_cutoff" },
  ];

  return (
    <div className="p-6 space-y-4">
      <div className="flex items-center gap-2 mb-2">
        <Shield className="w-5 h-5 text-blue-600" />
        <h3 className="font-semibold text-gray-900">Guardian Section 20 — Permission Policies</h3>
      </div>
      <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 text-sm text-blue-800">
        All capability executions pass through the Guardian's RiskEngine. DESTRUCTIVE operations are gated 
        by the Section 20 Human Approval mechanism. The Observational Agent is strictly read-only 
        and cannot trigger any capability execution.
      </div>
      <div className="space-y-3">
        {policies.map((p) => (
          <div key={p.level} className={`border rounded-lg p-4 ${p.color === "red" ? "border-red-200 bg-red-50" : p.color === "orange" ? "border-orange-200 bg-orange-50" : "border-blue-200 bg-blue-50"}`}>
            <div className="flex items-center gap-2 mb-1">
              {riskIcon(p.level)}
              <span className={`font-semibold text-sm ${p.color === "red" ? "text-red-800" : p.color === "orange" ? "text-orange-800" : "text-blue-800"}`}>
                {p.level}
              </span>
            </div>
            <p className={`text-sm mb-1 ${p.color === "red" ? "text-red-700" : p.color === "orange" ? "text-orange-700" : "text-blue-700"}`}>
              {p.description}
            </p>
            <p className="text-xs text-gray-500 font-mono">{p.examples}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

// ─── Generic Adapter Panel ────────────────────────────────────────────────────

function AdapterPanel({ adapterType, devices }: { adapterType: string; devices: Device[] }) {
  const filtered = devices.filter((d) => d.device_type?.toUpperCase() === adapterType);
  return (
    <div className="p-6 space-y-4">
      <div className="flex items-center gap-2">
        {adapterIcon(adapterType)}
        <h3 className="font-semibold text-gray-900">{adapterType} Adapter</h3>
        <span className="ml-auto text-xs text-gray-400">{filtered.length} device{filtered.length !== 1 ? "s" : ""}</span>
      </div>
      {filtered.length === 0 ? (
        <div className="bg-gray-50 border border-dashed rounded-lg p-8 text-center text-gray-400 text-sm">
          No {adapterType.toLowerCase()} devices registered. Run Auto-Discover to detect available devices.
        </div>
      ) : (
        <div className="grid gap-3">
          {filtered.map((d) => (
            <div key={d.device_id} className="bg-white border rounded-lg p-4">
              <div className="flex items-center justify-between">
                <div>
                  <div className="font-medium text-gray-900">{d.name}</div>
                  <div className="text-xs text-gray-400">{d.device_id}</div>
                </div>
                <div className="flex gap-2">
                  <span className={statusBadge(d.connection_status)}>{d.connection_status}</span>
                  <span className={statusBadge(d.health_status)}>{d.health_status}</span>
                </div>
              </div>
              {d.platform && (
                <div className="mt-2 text-xs text-gray-500">Platform: {d.platform}</div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ─── Main Component ───────────────────────────────────────────────────────────

export default function UniversalAccessView() {
  const [activeTab, setActiveTab] = useState("overview");
  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [devices, setDevices] = useState<Device[]>([]);
  const [services, setServices] = useState<Service[]>([]);
  const [credentials, setCredentials] = useState<Credential[]>([]);
  const [audits, setAudits] = useState<AuditRecord[]>([]);
  const [health, setHealth] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" } | null>(null);

  const showToast = (msg: string, type: "success" | "error" = "success") => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 3000);
  };

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, dev, svc, cred, aud, hlth] = await Promise.allSettled([
        apiFetch("/overview"),
        apiFetch("/devices"),
        apiFetch("/services"),
        apiFetch("/credentials"),
        apiFetch("/audits?limit=100"),
        apiFetch("/health"),
      ]);
      if (ov.status === "fulfilled") setOverview(ov.value);
      if (dev.status === "fulfilled") setDevices(dev.value.devices || []);
      if (svc.status === "fulfilled") setServices(svc.value.services || []);
      if (cred.status === "fulfilled") setCredentials(cred.value.credentials || []);
      if (aud.status === "fulfilled") setAudits(aud.value.audits || []);
      if (hlth.status === "fulfilled") setHealth(hlth.value.health || {});
    } catch (e: unknown) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
    const interval = setInterval(loadAll, 30000);
    return () => clearInterval(interval);
  }, [loadAll]);

  const handleEmergencyStop = async () => {
    if (!confirm("Trigger Emergency Stop? This halts all capability executions immediately.")) return;
    try {
      await apiFetch("/emergency-stop", { method: "POST", body: JSON.stringify({ reason: "owner_ui_command" }) });
      showToast("Emergency Stop activated", "error");
      loadAll();
    } catch (e: unknown) {
      showToast(`Error: ${e}`, "error");
    }
  };

  const handleResume = async () => {
    try {
      await apiFetch("/emergency-resume", { method: "POST" });
      showToast("Universal Access resumed");
      loadAll();
    } catch (e: unknown) {
      showToast(`Error: ${e}`, "error");
    }
  };

  const handleAutoDiscover = async () => {
    try {
      await apiFetch("/auto-discover", { method: "POST" });
      showToast("Auto-discovery complete");
      loadAll();
    } catch (e: unknown) {
      showToast(`Error: ${e}`, "error");
    }
  };

  const handleRevoke = async (credId: string) => {
    if (!confirm("Revoke this credential?")) return;
    try {
      await apiFetch(`/credentials/${credId}`, { method: "DELETE" });
      showToast("Credential revoked");
      loadAll();
    } catch (e: unknown) {
      showToast(`Error: ${e}`, "error");
    }
  };

  const renderTab = () => {
    switch (activeTab) {
      case "overview":
        return <OverviewTab overview={overview} onRefresh={loadAll} onEmergencyStop={handleEmergencyStop} onResume={handleResume} />;
      case "devices":
        return <DevicesTab devices={devices} onAutoDiscover={handleAutoDiscover} />;
      case "desktop":
        return <AdapterPanel adapterType="DESKTOP" devices={devices} />;
      case "browser":
        return <AdapterPanel adapterType="BROWSER" devices={devices} />;
      case "android":
        return <AdapterPanel adapterType="MOBILE" devices={devices} />;
      case "cloud":
        return <AdapterPanel adapterType="CLOUD" devices={devices} />;
      case "applications":
        return <AdapterPanel adapterType="APPLICATION" devices={devices} />;
      case "iot":
        return <AdapterPanel adapterType="IOT" devices={devices} />;
      case "credentials":
        return <CredentialsTab credentials={credentials} onRevoke={handleRevoke} />;
      case "permissions":
        return <PermissionsTab />;
      case "audits":
        return <AuditLogTab audits={audits} />;
      case "health":
        return <HealthTab health={health} />;
      default:
        return null;
    }
  };

  return (
    <div className="flex flex-col h-full bg-gray-50">
      {/* Header */}
      <div className="bg-white border-b px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-gradient-to-br from-blue-500 to-purple-600 rounded-lg flex items-center justify-center">
            <Server className="w-4 h-4 text-white" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-gray-900">Universal Access</h1>
            <p className="text-xs text-gray-500">Stage 10 — Device, Service & Environment Control</p>
          </div>
        </div>
        {loading && <RefreshCw className="w-4 h-4 text-blue-500 animate-spin" />}
        {error && (
          <div className="text-xs text-red-500 flex items-center gap-1">
            <AlertTriangle className="w-3 h-3" /> {error}
          </div>
        )}
      </div>

      {/* Tabs */}
      <div className="bg-white border-b overflow-x-auto">
        <div className="flex">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-1.5 px-4 py-3 text-sm whitespace-nowrap border-b-2 transition-colors ${
                activeTab === tab.id
                  ? "border-blue-500 text-blue-600 font-medium"
                  : "border-transparent text-gray-500 hover:text-gray-700"
              }`}
            >
              {tab.icon} {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto">
        {renderTab()}
      </div>

      {/* Toast */}
      {toast && (
        <div className={`fixed bottom-4 right-4 px-4 py-2 rounded-lg shadow-lg text-sm text-white ${toast.type === "error" ? "bg-red-600" : "bg-green-600"}`}>
          {toast.msg}
        </div>
      )}
    </div>
  );
}
