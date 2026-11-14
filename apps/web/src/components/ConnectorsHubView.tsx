"use client";

import React, { useEffect, useState } from "react";
import {
  Plug,
  Plus,
  RefreshCw,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Play,
  Shield,
  Layers,
  History,
  Activity,
  Sliders,
  ExternalLink,
  Lock,
  Search,
  Trash2,
  PowerOff,
  Code,
  Globe,
  Terminal,
  Radio,
  FileText,
} from "lucide-react";

type HubTab = "all" | "add" | "tools" | "activity";

interface Connector {
  id: string;
  name: string;
  display_name: string;
  description: string;
  connector_type: string;
  provider: string;
  status: string;
  auth_type: string;
  is_enabled: boolean;
  tool_count: number;
  enabled_tool_count: number;
  last_connected_at: string | null;
  last_health_check_at: string | null;
  last_error: string | null;
}

interface Capability {
  tool_id: string;
  connector_id: string;
  connector_name: string;
  name: string;
  description: string;
  risk_level: string;
  input_schema: any;
  is_enabled: boolean;
  requires_approval: boolean;
  timeout_seconds: number;
}

interface ExecutionLog {
  id: string;
  connector_id: string;
  tool_id: string;
  initiated_by: string;
  input_summary: any;
  permission_decision: string;
  status: string;
  duration_ms: number;
  response_summary: any;
  error_message: string | null;
  created_at: string;
}

export default function ConnectorsHubView() {
  const [activeTab, setActiveTab] = useState<HubTab>("all");
  const [connectors, setConnectors] = useState<Connector[]>([]);
  const [tools, setTools] = useState<Capability[]>([]);
  const [activityLogs, setActivityLogs] = useState<ExecutionLog[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [searchTerm, setSearchTerm] = useState<string>("");
  const [testingId, setTestingId] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<any | null>(null);

  // Add Wizard State
  const [wizardStep, setWizardStep] = useState<number>(1);
  const [newType, setNewType] = useState<string>("MCP");
  const [newName, setNewName] = useState<string>("");
  const [newDisplayName, setNewDisplayName] = useState<string>("");
  const [newDesc, setNewDesc] = useState<string>("");
  const [newAuthType, setNewAuthType] = useState<string>("NONE");
  const [newUrl, setNewUrl] = useState<string>("");
  const [newCommand, setNewCommand] = useState<string>("");
  const [newArgs, setNewArgs] = useState<string>("");
  const [credentialRows, setCredentialRows] = useState<Array<{ key: string; value: string }>>([{ key: "api_key", value: "" }]);
  const [newSpecRaw, setNewSpecRaw] = useState<string>("");
  const [creating, setCreating] = useState<boolean>(false);

  // Interactive Execution Modal
  const [executingTool, setExecutingTool] = useState<Capability | null>(null);
  const [execParams, setExecParams] = useState<string>("{}");
  const [execOutput, setExecOutput] = useState<any | null>(null);
  const [isExecuting, setIsExecuting] = useState<boolean>(false);
  const [pendingApproval, setPendingApproval] = useState<{ id: string; parameters: any } | null>(null);

  const fetchAll = async () => {
    setLoading(true);
    try {
      const [resConn, resTools, resAct] = await Promise.all([
        fetch("/api/v1/connectors"),
        fetch("/api/v1/connectors/registry/tools"),
        fetch("/api/v1/connectors/activity"),
      ]);
      if (resConn.ok) setConnectors(await resConn.json());
      if (resTools.ok) setTools(await resTools.json());
      if (resAct.ok) setActivityLogs(await resAct.json());
    } catch (e) {
      console.warn("Could not fetch connectors hub data:", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAll();
  }, [activeTab]);

  const handleTestConnection = async (id: string) => {
    setTestingId(id);
    setTestResult(null);
    try {
      const res = await fetch(`/api/v1/connectors/${id}/test`, { method: "POST" });
      const data = await res.json();
      setTestResult({ id, ...data });
      fetchAll();
    } catch (e: any) {
      setTestResult({ id, success: false, message: e.message });
    } finally {
      setTestingId(null);
    }
  };

  const handleToggleTool = async (connectorId: string, toolId: string, currentState: boolean) => {
    try {
      await fetch(`/api/v1/connectors/${connectorId}/tools/${encodeURIComponent(toolId)}/toggle?is_enabled=${!currentState}`, {
        method: "POST",
      });
      fetchAll();
    } catch (e) {
      console.error("Toggle failed:", e);
    }
  };

  const handleDisconnect = async (id: string) => {
    if (!confirm("Are you sure you want to disconnect this tool? It will be disabled from the AI Brain.")) return;
    try {
      await fetch(`/api/v1/connectors/${id}/disconnect`, { method: "POST" });
      fetchAll();
    } catch (e) {
      console.error("Disconnect failed:", e);
    }
  };

  const handleCreateConnector = async () => {
    setCreating(true);
    try {
      const payload: any = {
        name: newName || newDisplayName.toLowerCase().replace(/\s+/g, "_"),
        display_name: newDisplayName || newName,
        description: newDesc,
        connector_type: newType,
        auth_type: newAuthType,
        config: {},
        credentials: {},
        auto_discover: true,
      };

      if (newType === "MCP") {
        if (newUrl) {
          payload.config = { transport: "sse", url: newUrl };
        } else {
          payload.config = {
            transport: "stdio",
            command: newCommand || "python",
            args: newArgs ? newArgs.split(" ") : [],
          };
        }
      } else if (newType === "REST_OPENAPI") {
        if (newSpecRaw) payload.config.spec_raw = newSpecRaw;
        if (newUrl) payload.config.spec_url = newUrl;
      } else if (newType === "CUSTOM_HTTP") {
        payload.config = { base_url: newUrl, endpoints: [] };
      } else if (newType === "WEBHOOK") {
        payload.config = { direction: "OUTGOING", target_url: newUrl };
      } else if (newType === "LOCAL_CLI") {
        payload.config = { allowed_executables: ["ffmpeg", "ffprobe", "python", "git"] };
      }

      const credentialEntries = credentialRows.filter((item) => item.key.trim() && item.value);
      const credentialKeys = credentialEntries.map((item) => item.key.trim());
      if (new Set(credentialKeys).size !== credentialKeys.length) {
        alert("Credential names must be unique.");
        return;
      }
      payload.credentials = Object.fromEntries(credentialEntries.map((item) => [item.key.trim(), item.value]));

      const res = await fetch("/api/v1/connectors", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const err = await res.json();
        alert(`Failed to create connector: ${err.detail || "Error"}`);
        return;
      }

      alert("Connector created and registered successfully!");
      setCredentialRows([{ key: "api_key", value: "" }]);
      setActiveTab("all");
      setWizardStep(1);
      fetchAll();
    } catch (e: any) {
      alert(`Error creating connector: ${e.message}`);
    } finally {
      setCreating(false);
    }
  };

  const handleExecuteOperation = async () => {
    if (!executingTool) return;
    setIsExecuting(true);
    setExecOutput(null);
    try {
      let params = {};
      try {
        params = JSON.parse(execParams);
      } catch (e) {
        alert("Invalid JSON parameters");
        setIsExecuting(false);
        return;
      }

      const res = await fetch(`/api/v1/connectors/execute/${encodeURIComponent(executingTool.tool_id)}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ parameters: params }),
      });
      const data = await res.json();
      setExecOutput(data);
      if (data.status === "APPROVAL_REQUIRED") {
        const approvalRes = await fetch(`/api/v1/connectors/approvals?tool_id=${encodeURIComponent(executingTool.tool_id)}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ parameters: params }),
        });
        const approvalData = await approvalRes.json();
        if (!approvalRes.ok) throw new Error(approvalData.detail || "Could not create the approval request.");
        setPendingApproval({ id: approvalData.approval_id, parameters: params });
      } else {
        setPendingApproval(null);
      }
      fetchAll();
    } catch (e: any) {
      setExecOutput({ success: false, error_message: e.message });
    } finally {
      setIsExecuting(false);
    }
  };

  const handleApproveAndExecute = async () => {
    if (!executingTool || !pendingApproval) return;
    setIsExecuting(true);
    try {
      const approveRes = await fetch(`/api/v1/connectors/approvals/${encodeURIComponent(pendingApproval.id)}/approve`, { method: "POST" });
      const approveData = await approveRes.json();
      if (!approveRes.ok) throw new Error(approveData.detail || "Approval failed.");
      const executeRes = await fetch(`/api/v1/connectors/execute/${encodeURIComponent(executingTool.tool_id)}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ parameters: pendingApproval.parameters, approval_id: pendingApproval.id }),
      });
      const executeData = await executeRes.json();
      setExecOutput(executeData);
      setPendingApproval(null);
      fetchAll();
    } catch (e: any) {
      setExecOutput({ success: false, error_message: e.message });
    } finally {
      setIsExecuting(false);
    }
  };

  const renderStatusBadge = (status: string) => {
    switch (status) {
      case "CONNECTED":
        return (
          <span className="flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
            <CheckCircle2 className="w-3.5 h-3.5" /> Connected
          </span>
        );
      case "CONNECTING":
        return (
          <span className="flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-500/10 text-blue-400 border border-blue-500/20">
            <RefreshCw className="w-3.5 h-3.5 animate-spin" /> Connecting
          </span>
        );
      case "DEGRADED":
        return (
          <span className="flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/20">
            <AlertTriangle className="w-3.5 h-3.5" /> Degraded
          </span>
        );
      case "DISCONNECTED":
        return (
          <span className="flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-gray-500/10 text-gray-400 border border-gray-500/20">
            <PowerOff className="w-3.5 h-3.5" /> Disconnected
          </span>
        );
      default:
        return (
          <span className="flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-red-500/10 text-red-400 border border-red-500/20">
            <XCircle className="w-3.5 h-3.5" /> {status}
          </span>
        );
    }
  };

  const renderRiskBadge = (risk: string) => {
    switch (risk) {
      case "READ":
        return <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-blue-500/15 text-blue-400 border border-blue-500/30">READ</span>;
      case "WRITE":
        return <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-amber-500/15 text-amber-400 border border-amber-500/30">WRITE</span>;
      case "DESTRUCTIVE":
        return <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-red-500/15 text-red-400 border border-red-500/30">DESTRUCTIVE</span>;
      case "EXTERNAL_ACTION":
        return <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-purple-500/15 text-purple-400 border border-purple-500/30">EXTERNAL</span>;
      default:
        return <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-gray-500/15 text-gray-400">{risk}</span>;
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-surface-800">
        <div>
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-lg bg-brand-500/10 text-brand-400 border border-brand-500/20">
              <Plug className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white tracking-tight">Universal Connectors Hub</h1>
              <p className="text-xs text-gray-400 mt-0.5">
                Connect external MCP servers, OpenAPI REST services, Webhooks, and CLI tools for Creator Brain.
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={fetchAll}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-surface-700 hover:bg-surface-800 text-xs text-gray-300 font-medium transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
          <button
            onClick={() => setActiveTab("add")}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-brand-600 hover:bg-brand-500 text-xs font-semibold text-white shadow-lg shadow-brand-600/20 transition"
          >
            <Plus className="w-3.5 h-3.5" /> Add Connector
          </button>
        </div>
      </div>

      {/* Navigation Subtabs */}
      <div className="flex border-b border-surface-800 gap-1 text-xs">
        <button
          onClick={() => setActiveTab("all")}
          className={`flex items-center gap-2 px-4 py-2.5 font-medium border-b-2 transition ${
            activeTab === "all"
              ? "border-brand-500 text-white bg-surface-800/40"
              : "border-transparent text-gray-400 hover:text-gray-200"
          }`}
        >
          <Globe className="w-4 h-4" /> All Connections
          <span className="px-1.5 py-0.2 rounded-full bg-surface-800 text-[10px] text-gray-300">
            {connectors.length}
          </span>
        </button>

        <button
          onClick={() => setActiveTab("add")}
          className={`flex items-center gap-2 px-4 py-2.5 font-medium border-b-2 transition ${
            activeTab === "add"
              ? "border-brand-500 text-white bg-surface-800/40"
              : "border-transparent text-gray-400 hover:text-gray-200"
          }`}
        >
          <Plus className="w-4 h-4" /> Add Connector Wizard
        </button>

        <button
          onClick={() => setActiveTab("tools")}
          className={`flex items-center gap-2 px-4 py-2.5 font-medium border-b-2 transition ${
            activeTab === "tools"
              ? "border-brand-500 text-white bg-surface-800/40"
              : "border-transparent text-gray-400 hover:text-gray-200"
          }`}
        >
          <Layers className="w-4 h-4" /> Tools & Permissions
          <span className="px-1.5 py-0.2 rounded-full bg-surface-800 text-[10px] text-gray-300">
            {tools.length}
          </span>
        </button>

        <button
          onClick={() => setActiveTab("activity")}
          className={`flex items-center gap-2 px-4 py-2.5 font-medium border-b-2 transition ${
            activeTab === "activity"
              ? "border-brand-500 text-white bg-surface-800/40"
              : "border-transparent text-gray-400 hover:text-gray-200"
          }`}
        >
          <History className="w-4 h-4" /> Execution History & Audit
        </button>
      </div>

      {/* TAB 1: ALL CONNECTIONS */}
      {activeTab === "all" && (
        <div className="space-y-4">
          {connectors.length === 0 ? (
            <div className="rounded-xl border border-surface-800 bg-surface-850/50 p-12 text-center space-y-3">
              <Plug className="w-10 h-10 text-gray-600 mx-auto" />
              <h3 className="text-base font-semibold text-white">No Connectors Configured Yet</h3>
              <p className="text-xs text-gray-400 max-w-md mx-auto">
                Connect your first external tool or API to give Creator Brain superpowers.
              </p>
              <button
                onClick={() => setActiveTab("add")}
                className="mt-2 inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-brand-600 hover:bg-brand-500 text-xs font-semibold text-white transition"
              >
                <Plus className="w-4 h-4" /> Launch Connection Wizard
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {connectors.map((c) => (
                <div
                  key={c.id}
                  className="rounded-xl border border-surface-800 bg-surface-850 p-5 space-y-4 hover:border-surface-700 transition flex flex-col justify-between"
                >
                  <div className="space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="flex items-center gap-2">
                          <h3 className="font-bold text-white text-sm">{c.display_name}</h3>
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-surface-800 text-gray-400">
                            {c.connector_type}
                          </span>
                        </div>
                        <p className="text-xs text-gray-400 mt-1 line-clamp-2">{c.description || "No description provided."}</p>
                      </div>
                      {renderStatusBadge(c.status)}
                    </div>

                    <div className="rounded-lg bg-surface-900 p-3 space-y-1.5 text-xs border border-surface-800">
                      <div className="flex justify-between text-gray-400">
                        <span>Tools Registered:</span>
                        <span className="font-semibold text-white">
                          {c.enabled_tool_count} / {c.tool_count} enabled
                        </span>
                      </div>
                      <div className="flex justify-between text-gray-400">
                        <span>Auth Mode:</span>
                        <span className="font-mono text-gray-300">{c.auth_type}</span>
                      </div>
                      {c.last_health_check_at && (
                        <div className="flex justify-between text-gray-400">
                          <span>Last Health Check:</span>
                          <span className="text-gray-300">
                            {new Date(c.last_health_check_at).toLocaleTimeString()}
                          </span>
                        </div>
                      )}
                      {c.last_error && (
                        <div className="text-[11px] text-red-400 bg-red-500/10 p-1.5 rounded border border-red-500/20">
                          Error: {c.last_error}
                        </div>
                      )}
                    </div>

                    {testResult && testResult.id === c.id && (
                      <div
                        className={`p-2.5 rounded text-xs border ${
                          testResult.success
                            ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                            : "bg-red-500/10 text-red-400 border-red-500/20"
                        }`}
                      >
                        {testResult.message} ({testResult.latency_ms}ms)
                      </div>
                    )}
                  </div>

                  <div className="flex items-center justify-between pt-3 border-t border-surface-800 gap-2">
                    <button
                      onClick={() => handleTestConnection(c.id)}
                      disabled={testingId === c.id}
                      className="flex-1 flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-surface-700 hover:bg-surface-800 text-xs font-medium text-gray-300 transition"
                    >
                      <Activity className={`w-3.5 h-3.5 ${testingId === c.id ? "animate-spin" : ""}`} /> Test
                    </button>
                    <button
                      onClick={() => handleDisconnect(c.id)}
                      className="px-2.5 py-1.5 rounded-lg border border-red-900/40 hover:bg-red-500/10 text-xs font-medium text-red-400 transition"
                      title="Disconnect Connector"
                    >
                      <PowerOff className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 2: ADD CONNECTOR WIZARD */}
      {activeTab === "add" && (
        <div className="max-w-2xl mx-auto rounded-xl border border-surface-800 bg-surface-850 p-6 space-y-6">
          <div className="flex items-center justify-between border-b border-surface-800 pb-4">
            <div>
              <h2 className="text-base font-bold text-white">Add New External Connector</h2>
              <p className="text-xs text-gray-400">Step {wizardStep} of 3</p>
            </div>
            <span className="text-xs font-mono px-2 py-0.5 rounded bg-brand-500/10 text-brand-400">
              Universal Connector Hub
            </span>
          </div>

          {/* Step 1: Select Type */}
          {wizardStep === 1 && (
            <div className="space-y-4">
              <label className="text-xs font-semibold text-gray-300 uppercase tracking-wider">
                Select Connection Interface
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {[
                  { id: "MCP", label: "Model Context Protocol (MCP)", desc: "Stdio process or Streamable HTTP/SSE MCP server", icon: Terminal },
                  { id: "REST_OPENAPI", label: "REST API (OpenAPI 3.0/3.1)", desc: "Import specification via URL, JSON or YAML", icon: Globe },
                  { id: "CUSTOM_HTTP", label: "Custom HTTP Endpoint", desc: "Configure custom REST call with parameters & headers", icon: Code },
                  { id: "WEBHOOK", label: "Webhook Integration", desc: "HMAC signed incoming triggers or outgoing dispatch", icon: Radio },
                  { id: "LOCAL_CLI", label: "Local CLI Tool (Sandboxed)", desc: "Controlled execution of FFmpeg, Python, or Git", icon: FileText },
                ].map((t) => (
                  <button
                    key={t.id}
                    onClick={() => setNewType(t.id)}
                    className={`p-3.5 rounded-xl border text-left flex items-start gap-3 transition ${
                      newType === t.id
                        ? "border-brand-500 bg-brand-500/10 text-white"
                        : "border-surface-800 bg-surface-900/60 text-gray-400 hover:border-surface-700"
                    }`}
                  >
                    <t.icon className={`w-5 h-5 mt-0.5 ${newType === t.id ? "text-brand-400" : "text-gray-500"}`} />
                    <div>
                      <div className="text-xs font-bold text-white">{t.label}</div>
                      <div className="text-[11px] text-gray-400 mt-0.5">{t.desc}</div>
                    </div>
                  </button>
                ))}
              </div>

              <div className="pt-4 flex justify-end">
                <button
                  onClick={() => setWizardStep(2)}
                  className="px-4 py-2 rounded-lg bg-brand-600 hover:bg-brand-500 text-xs font-semibold text-white transition"
                >
                  Continue to Configuration →
                </button>
              </div>
            </div>
          )}

          {/* Step 2: Configuration */}
          {wizardStep === 2 && (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-gray-300 mb-1">Connector Display Name</label>
                <input
                  type="text"
                  placeholder="e.g. GitHub API, Karaikudi Audio Engine, Local FFmpeg"
                  value={newDisplayName}
                  onChange={(e) => setNewDisplayName(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-surface-900 border border-surface-700 text-white text-xs focus:border-brand-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-300 mb-1">Description</label>
                <input
                  type="text"
                  placeholder="Brief description for Creator Brain capability matching"
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-surface-900 border border-surface-700 text-white text-xs focus:border-brand-500 focus:outline-none"
                />
              </div>

              {newType === "MCP" && (
                <div className="space-y-3 pt-2 border-t border-surface-800">
                  <div>
                    <label className="block text-xs font-semibold text-gray-300 mb-1">MCP Transport</label>
                    <div className="text-[11px] text-gray-400 mb-2">
                      Enter an executable command for local stdio MCP, OR an HTTP/SSE URL for remote streamable MCP.
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs text-gray-400 mb-1">Executable Command (Stdio)</label>
                    <input
                      type="text"
                      placeholder="e.g. python, node, npx"
                      value={newCommand}
                      onChange={(e) => setNewCommand(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg bg-surface-900 border border-surface-700 text-white text-xs focus:border-brand-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-gray-400 mb-1">Arguments</label>
                    <input
                      type="text"
                      placeholder="e.g. scripts/run_operator_mcp.py"
                      value={newArgs}
                      onChange={(e) => setNewArgs(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg bg-surface-900 border border-surface-700 text-white text-xs focus:border-brand-500 focus:outline-none"
                    />
                  </div>
                  <div className="text-center text-xs text-gray-500">— OR —</div>
                  <div>
                    <label className="block text-xs text-gray-400 mb-1">Remote Streamable HTTP / SSE URL</label>
                    <input
                      type="text"
                      placeholder="e.g. http://127.0.0.1:8000/mcp/sse"
                      value={newUrl}
                      onChange={(e) => setNewUrl(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg bg-surface-900 border border-surface-700 text-white text-xs focus:border-brand-500 focus:outline-none"
                    />
                  </div>
                </div>
              )}

              {newType === "REST_OPENAPI" && (
                <div className="space-y-3 pt-2 border-t border-surface-800">
                  <div>
                    <label className="block text-xs font-semibold text-gray-300 mb-1">OpenAPI Specification URL</label>
                    <input
                      type="text"
                      placeholder="e.g. https://petstore.swagger.io/v2/swagger.json"
                      value={newUrl}
                      onChange={(e) => setNewUrl(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg bg-surface-900 border border-surface-700 text-white text-xs focus:border-brand-500 focus:outline-none"
                    />
                  </div>
                  <div className="text-center text-xs text-gray-500">— OR Paste JSON / YAML Raw —</div>
                  <div>
                    <textarea
                      rows={4}
                      placeholder='{"openapi": "3.0.0", "paths": {...}}'
                      value={newSpecRaw}
                      onChange={(e) => setNewSpecRaw(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg bg-surface-900 border border-surface-700 text-white text-xs font-mono focus:border-brand-500 focus:outline-none"
                    />
                  </div>
                </div>
              )}

              {(newType === "CUSTOM_HTTP" || newType === "WEBHOOK") && (
                <div className="space-y-3 pt-2 border-t border-surface-800">
                  <div>
                    <label className="block text-xs font-semibold text-gray-300 mb-1">Target Endpoint URL</label>
                    <input
                      type="text"
                      placeholder="https://api.example.com/v1"
                      value={newUrl}
                      onChange={(e) => setNewUrl(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg bg-surface-900 border border-surface-700 text-white text-xs focus:border-brand-500 focus:outline-none"
                    />
                  </div>
                </div>
              )}

              <div className="pt-4 flex justify-between">
                <button
                  onClick={() => setWizardStep(1)}
                  className="px-3 py-1.5 rounded-lg border border-surface-700 text-xs text-gray-300 hover:bg-surface-800 transition"
                >
                  ← Back
                </button>
                <button
                  onClick={() => setWizardStep(3)}
                  className="px-4 py-2 rounded-lg bg-brand-600 hover:bg-brand-500 text-xs font-semibold text-white transition"
                >
                  Configure Authentication →
                </button>
              </div>
            </div>
          )}

          {/* Step 3: Authentication & Save */}
          {wizardStep === 3 && (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-gray-300 mb-1">Authentication Method</label>
                <select
                  value={newAuthType}
                  onChange={(e) => setNewAuthType(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-surface-900 border border-surface-700 text-white text-xs focus:border-brand-500 focus:outline-none"
                >
                  <option value="NONE">None / Public API</option>
                  <option value="API_KEY">API Key (X-API-Key / Header)</option>
                  <option value="BEARER_TOKEN">Bearer Token</option>
                  <option value="BASIC">Basic Authentication</option>
                  <option value="CUSTOM_HEADER">Custom Authentication Header</option>
                </select>
              </div>

              {newAuthType !== "NONE" && (
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <label className="block text-xs font-semibold text-gray-300">Credential values</label>
                    <button type="button" onClick={() => setCredentialRows((rows) => [...rows, { key: "", value: "" }])} className="inline-flex items-center gap-1 text-[11px] text-cyan-300 hover:text-cyan-200">
                      <Plus className="h-3 w-3" /> Add credential
                    </button>
                  </div>
                  {credentialRows.map((item, index) => (
                    <div key={index} className="flex gap-2">
                      <input aria-label={`Credential name ${index + 1}`} placeholder="Credential name (e.g. api_key, token)" value={item.key} onChange={(e) => setCredentialRows((rows) => rows.map((row, i) => i === index ? { ...row, key: e.target.value } : row))} className="min-w-0 flex-1 rounded-lg border border-surface-700 bg-surface-900 px-3 py-2 text-xs text-white" />
                      <div className="relative min-w-0 flex-[1.3]">
                        <input aria-label={`Credential value ${index + 1}`} type="password" autoComplete="new-password" placeholder="Secret value" value={item.value} onChange={(e) => setCredentialRows((rows) => rows.map((row, i) => i === index ? { ...row, value: e.target.value } : row))} className="w-full rounded-lg border border-surface-700 bg-surface-900 px-3 py-2 pr-8 text-xs text-white" />
                        <Lock className="absolute right-2.5 top-2.5 h-3.5 w-3.5 text-gray-500" />
                      </div>
                      {credentialRows.length > 1 && <button type="button" aria-label={`Remove credential ${index + 1}`} onClick={() => setCredentialRows((rows) => rows.filter((_, i) => i !== index))} className="rounded border border-surface-700 px-2 text-gray-400 hover:text-rose-300"><Trash2 className="h-3.5 w-3.5" /></button>}
                    </div>
                  ))}
                  <p className="text-[11px] text-gray-400">Add as many named credentials as the connector needs. Values are encrypted at rest and redacted from execution summaries.</p>
                </div>
              )}

              <div className="rounded-lg bg-surface-900/80 p-3.5 border border-surface-800 text-xs space-y-1">
                <div className="font-semibold text-white">Security & Capability Invariants:</div>
                <div className="text-gray-400">• Strict SSRF Network Guard active (private network probing forbidden).</div>
                <div className="text-gray-400">• Automatic protocol handshake and tool capability discovery.</div>
                <div className="text-gray-400">• Destructive and external publishing actions require explicit owner approval.</div>
              </div>

              <div className="pt-4 flex justify-between">
                <button
                  onClick={() => setWizardStep(2)}
                  className="px-3 py-1.5 rounded-lg border border-surface-700 text-xs text-gray-300 hover:bg-surface-800 transition"
                >
                  ← Back
                </button>
                <button
                  onClick={handleCreateConnector}
                  disabled={creating}
                  className="px-5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-bold text-white shadow-lg shadow-emerald-600/20 transition flex items-center gap-1.5"
                >
                  {creating ? <RefreshCw className="w-4 h-4 animate-spin" /> : <CheckCircle2 className="w-4 h-4" />}
                  Register & Connect Tool
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 3: TOOLS & PERMISSIONS */}
      {activeTab === "tools" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between gap-4">
            <div className="relative flex-1 max-w-sm">
              <input
                type="text"
                placeholder="Search tools by capability or name..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full pl-8 pr-3 py-2 rounded-lg bg-surface-850 border border-surface-700 text-white text-xs focus:border-brand-500 focus:outline-none"
              />
              <Search className="w-4 h-4 text-gray-500 absolute left-2.5 top-2.5" />
            </div>

            <div className="text-xs text-gray-400">
              Showing {tools.filter((t) => t.tool_id.includes(searchTerm) || t.description.toLowerCase().includes(searchTerm.toLowerCase())).length} registered tools
            </div>
          </div>

          <div className="rounded-xl border border-surface-800 bg-surface-850 overflow-hidden">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-surface-800 bg-surface-900/60 text-gray-400">
                  <th className="py-3 px-4 font-semibold">Tool Identifier</th>
                  <th className="py-3 px-4 font-semibold">Connector</th>
                  <th className="py-3 px-4 font-semibold">Risk Level</th>
                  <th className="py-3 px-4 font-semibold">Description</th>
                  <th className="py-3 px-4 font-semibold">Approval Policy</th>
                  <th className="py-3 px-4 font-semibold text-center">Status</th>
                  <th className="py-3 px-4 font-semibold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-800 text-gray-300">
                {tools
                  .filter((t) => t.tool_id.includes(searchTerm) || t.description.toLowerCase().includes(searchTerm.toLowerCase()))
                  .map((t) => (
                    <tr key={t.tool_id} className="hover:bg-surface-800/40 transition">
                      <td className="py-3 px-4 font-mono font-medium text-white">{t.tool_id}</td>
                      <td className="py-3 px-4 text-gray-400">{t.connector_name}</td>
                      <td className="py-3 px-4">{renderRiskBadge(t.risk_level)}</td>
                      <td className="py-3 px-4 max-w-xs truncate text-gray-300" title={t.description}>
                        {t.description}
                      </td>
                      <td className="py-3 px-4 text-gray-400">
                        {t.requires_approval ? (
                          <span className="text-amber-400 flex items-center gap-1">
                            <Shield className="w-3.5 h-3.5" /> Owner Approval
                          </span>
                        ) : (
                          <span className="text-gray-500">Autonomous</span>
                        )}
                      </td>
                      <td className="py-3 px-4 text-center">
                        <button
                          onClick={() => handleToggleTool(t.connector_id, t.tool_id, t.is_enabled)}
                          className={`px-2 py-0.5 rounded text-[11px] font-semibold transition ${
                            t.is_enabled
                              ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                              : "bg-gray-500/10 text-gray-400 border border-gray-500/30"
                          }`}
                        >
                          {t.is_enabled ? "Enabled" : "Disabled"}
                        </button>
                      </td>
                      <td className="py-3 px-4 text-right">
                        <button
                          onClick={() => {
                            setExecutingTool(t);
                            setExecParams(JSON.stringify(t.input_schema?.properties ? {} : {}, null, 2));
                            setExecOutput(null);
                          }}
                          className="px-2.5 py-1 rounded bg-surface-800 hover:bg-brand-600 hover:text-white text-gray-300 text-[11px] font-medium transition inline-flex items-center gap-1"
                        >
                          <Play className="w-3 h-3" /> Test Run
                        </button>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 4: ACTIVITY & AUDIT */}
      {activeTab === "activity" && (
        <div className="space-y-4">
          <div className="rounded-xl border border-surface-800 bg-surface-850 overflow-hidden">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-surface-800 bg-surface-900/60 text-gray-400">
                  <th className="py-3 px-4 font-semibold">Timestamp</th>
                  <th className="py-3 px-4 font-semibold">Tool Identifier</th>
                  <th className="py-3 px-4 font-semibold">Initiated By</th>
                  <th className="py-3 px-4 font-semibold">Permission Decision</th>
                  <th className="py-3 px-4 font-semibold">Duration</th>
                  <th className="py-3 px-4 font-semibold">Status</th>
                  <th className="py-3 px-4 font-semibold text-right">Summary</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-800 text-gray-300">
                {activityLogs.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-8 text-center text-gray-500">
                      No tool executions recorded yet.
                    </td>
                  </tr>
                ) : (
                  activityLogs.map((log) => (
                    <tr key={log.id} className="hover:bg-surface-800/40 transition">
                      <td className="py-3 px-4 text-gray-400 font-mono">
                        {new Date(log.created_at).toLocaleTimeString()}
                      </td>
                      <td className="py-3 px-4 font-mono font-medium text-white">{log.tool_id}</td>
                      <td className="py-3 px-4 text-gray-300">{log.initiated_by}</td>
                      <td className="py-3 px-4">
                        <span
                          className={`font-semibold ${
                            log.permission_decision === "ALLOWED"
                              ? "text-emerald-400"
                              : "text-amber-400"
                          }`}
                        >
                          {log.permission_decision}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-gray-400 font-mono">{log.duration_ms}ms</td>
                      <td className="py-3 px-4">
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                            log.status === "SUCCESS"
                              ? "bg-emerald-500/10 text-emerald-400"
                              : "bg-red-500/10 text-red-400"
                          }`}
                        >
                          {log.status}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-right font-mono text-[11px] text-gray-400 max-w-xs truncate">
                        {JSON.stringify(log.response_summary || log.error_message || {})}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Interactive Tool Test Modal */}
      {executingTool && (
        <div className="fixed inset-0 bg-black/70 flex items-center justify-center p-4 z-50">
          <div className="max-w-lg w-full rounded-xl border border-surface-700 bg-surface-850 p-6 space-y-4 shadow-2xl">
            <div className="flex items-center justify-between border-b border-surface-800 pb-3">
              <div>
                <h3 className="text-sm font-bold text-white flex items-center gap-2">
                  <Play className="w-4 h-4 text-brand-400" /> Test Execute: {executingTool.name}
                </h3>
                <span className="text-[11px] text-gray-400 font-mono">{executingTool.tool_id}</span>
              </div>
              <button
                onClick={() => setExecutingTool(null)}
                className="text-gray-400 hover:text-white text-xs font-bold px-2 py-1"
              >
                ✕
              </button>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1">
                JSON Input Arguments (Validated against schema)
              </label>
              <textarea
                rows={5}
                value={execParams}
                onChange={(e) => { setExecParams(e.target.value); setPendingApproval(null); }}
                className="w-full px-3 py-2 rounded-lg bg-surface-900 border border-surface-700 text-white font-mono text-xs focus:border-brand-500 focus:outline-none"
              />
            </div>

            {execOutput && (
              <div className="space-y-1">
                <div className="text-xs font-semibold text-gray-300">Execution Output:</div>
                <pre className="p-3 rounded-lg bg-surface-900 border border-surface-800 text-[11px] font-mono text-gray-300 overflow-x-auto max-h-48">
                  {JSON.stringify(execOutput, null, 2)}
                </pre>
              </div>
            )}

            {pendingApproval && (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 space-y-2">
                <div className="text-xs font-semibold text-amber-200">Owner approval required</div>
                <p className="text-[11px] text-amber-100/80">Review the tool name and exact JSON arguments above. Approving will execute this action once; changing the arguments cancels this approval.</p>
                <pre className="text-[10px] text-amber-100/80 whitespace-pre-wrap break-all">{JSON.stringify(pendingApproval.parameters, null, 2)}</pre>
                <button onClick={handleApproveAndExecute} disabled={isExecuting} className="px-3 py-1.5 rounded-lg bg-amber-500 hover:bg-amber-400 text-xs font-semibold text-black disabled:opacity-50">
                  {isExecuting ? "Executing…" : "Approve exact action & execute once"}
                </button>
              </div>
            )}

            <div className="flex justify-end gap-2 pt-2 border-t border-surface-800">
              <button
                onClick={() => setExecutingTool(null)}
                className="px-3 py-1.5 rounded-lg border border-surface-700 text-xs text-gray-300 hover:bg-surface-800 transition"
              >
                Close
              </button>
              <button
                onClick={handleExecuteOperation}
                disabled={isExecuting}
                className="px-4 py-1.5 rounded-lg bg-brand-600 hover:bg-brand-500 text-xs font-semibold text-white transition flex items-center gap-1.5"
              >
                {isExecuting ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
                Run Operation
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
