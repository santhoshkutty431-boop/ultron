"use client";

import React, { useEffect, useState } from "react";
import {
  Zap,
  Shield,
  Activity,
  AlertTriangle,
  Play,
  Pause,
  XCircle,
  RefreshCw,
  CheckCircle2,
  Clock,
  Layers,
  Terminal,
  Cpu,
  Lock,
  Flame,
  ArrowRight,
  Filter,
  Eye,
  AlertOctagon,
} from "lucide-react";

type CoreTab = "intelligence" | "tasks" | "history" | "decision" | "emergency";

interface CoreStatusData {
  identity_active: boolean;
  core_available: boolean;
  active_model: string;
  active_tasks_count: number;
  subsystem_health: Record<string, string>;
  owner_authorized: boolean;
  emergency_stop_engaged: boolean;
}

interface TaskItem {
  id: string;
  parent_task_id: string | null;
  user_objective: string;
  status: string;
  priority: string;
  current_step: string | null;
  selected_model: string | null;
  selected_skills: string[];
  selected_connectors: string[];
  recovery_attempts: number;
  errors: any[];
  created_at: string | null;
  updated_at: string | null;
}

interface TaskDetail extends TaskItem {
  objectives: Array<{
    id: string;
    text: string;
    expected_result: string | null;
    status: string;
    constraints: string[];
  }>;
  execution_results: any[];
  verification_evidence: string | null;
}

export default function UltronCoreDashboard() {
  const [activeTab, setActiveTab] = useState<CoreTab>("intelligence");
  const [statusData, setStatusData] = useState<CoreStatusData | null>(null);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [selectedTask, setSelectedTask] = useState<TaskDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [taskInput, setTaskInput] = useState("");
  const [submissionResult, setSubmissionResult] = useState<any>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("ALL");

  const fetchStatus = async () => {
    try {
      const res = await fetch("/api/v1/core/status");
      if (res.ok) {
        const data = await res.json();
        setStatusData(data);
      }
    } catch (e) {
      console.warn("Could not fetch core status", e);
    }
  };

  const fetchTasks = async () => {
    setLoading(true);
    try {
      const url = statusFilter === "ALL" ? "/api/v1/core/tasks" : `/api/v1/core/tasks?status_filter=${statusFilter}`;
      const res = await fetch(url);
      if (res.ok) {
        const data = await res.json();
        setTasks(data);
      }
    } catch (e) {
      setErrorMsg("Failed to load tasks");
    } finally {
      setLoading(false);
    }
  };

  const fetchTaskDetail = async (taskId: string) => {
    try {
      const res = await fetch(`/api/v1/core/tasks/${taskId}`);
      if (res.ok) {
        const data = await res.json();
        setSelectedTask(data);
        setActiveTab("decision");
      }
    } catch (e) {
      console.warn("Could not fetch task detail", e);
    }
  };

  useEffect(() => {
    fetchStatus();
    fetchTasks();
    const interval = setInterval(() => {
      fetchStatus();
      fetchTasks();
    }, 5000);
    return () => clearInterval(interval);
  }, [statusFilter]);

  const handlePause = async (taskId: string) => {
    setActionLoading(taskId);
    try {
      const res = await fetch(`/api/v1/core/tasks/${taskId}/pause`, { method: "POST" });
      if (res.ok) fetchTasks();
    } finally {
      setActionLoading(null);
    }
  };

  const handleResume = async (taskId: string) => {
    setActionLoading(taskId);
    try {
      const res = await fetch(`/api/v1/core/tasks/${taskId}/resume`, { method: "POST" });
      if (res.ok) fetchTasks();
    } finally {
      setActionLoading(null);
    }
  };

  const handleCancel = async (taskId: string) => {
    setActionLoading(taskId);
    try {
      const res = await fetch(`/api/v1/core/tasks/${taskId}/cancel`, { method: "POST" });
      if (res.ok) fetchTasks();
    } finally {
      setActionLoading(null);
    }
  };

  const handleEmergencyStop = async (taskId: string) => {
    setActionLoading(taskId);
    try {
      const res = await fetch(`/api/v1/core/tasks/${taskId}/stop`, { method: "POST" });
      if (res.ok) {
        fetchStatus();
        fetchTasks();
      }
    } finally {
      setActionLoading(null);
    }
  };

  const handleCreateRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!taskInput.trim()) return;
    setLoading(true);
    setSubmissionResult(null);
    setErrorMsg(null);
    try {
      const res = await fetch("/api/v1/core/request", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_input: taskInput }),
      });
      if (res.ok) {
        const data = await res.json();
        setSubmissionResult(data);
        setTaskInput("");
        fetchTasks();
      } else {
        const err = await res.json();
        setErrorMsg(err.detail || "Request failed");
      }
    } catch (e: any) {
      setErrorMsg(e.message || "Network error");
    } finally {
      setLoading(false);
    }
  };

  const getStatusBadge = (st: string) => {
    switch (st) {
      case "COMPLETED":
        return <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-950 text-emerald-400 border border-emerald-800">COMPLETED</span>;
      case "EXECUTING":
        return <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-blue-950 text-blue-400 border border-blue-800 animate-pulse">EXECUTING</span>;
      case "PLANNING":
        return <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-indigo-950 text-indigo-400 border border-indigo-800">PLANNING</span>;
      case "WAITING_APPROVAL":
        return <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-purple-950 text-purple-400 border border-purple-800">WAITING APPROVAL</span>;
      case "BLOCKED":
        return <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-amber-950 text-amber-400 border border-amber-800">BLOCKED</span>;
      case "FAILED":
        return <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-rose-950 text-rose-400 border border-rose-800">FAILED</span>;
      case "CANCELLED":
        return <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-gray-800 text-gray-400 border border-gray-700">CANCELLED</span>;
      default:
        return <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-gray-900 text-gray-300 border border-gray-700">{st}</span>;
    }
  };

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="bg-gradient-to-r from-surface-850 via-surface-900 to-surface-850 border border-surface-800 rounded-xl p-6 shadow-xl relative overflow-hidden">
        <div className="absolute top-0 right-0 w-96 h-96 bg-brand-500/5 rounded-full blur-3xl pointer-events-none" />
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-lg bg-brand-500/10 border border-brand-500/20 text-brand-400">
                <Zap className="w-6 h-6" />
              </div>
              <div>
                <h2 className="text-xl font-bold text-white tracking-tight flex items-center gap-2">
                  ULTRON CORE
                  <span className="text-xs px-2 py-0.5 rounded bg-brand-600/30 text-brand-400 border border-brand-500/30 font-medium">
                    Central Intelligence & Stage 6
                  </span>
                </h2>
                <p className="text-xs text-gray-400">
                  Single Central Authority • Replaceable Reasoning Engines • Section 20 Human Governance
                </p>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={() => { fetchStatus(); fetchTasks(); }}
              className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-surface-800 hover:bg-surface-750 text-gray-300 text-xs transition"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Refresh
            </button>
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-emerald-950/60 border border-emerald-800 text-emerald-400 text-xs font-medium">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              Core Active
            </div>
          </div>
        </div>

        {/* Tab Navigation */}
        <div className="flex border-b border-surface-800 mt-6 gap-2">
          {[
            { id: "intelligence", label: "Central Intelligence", icon: Cpu },
            { id: "tasks", label: "Active Tasks", icon: Activity, count: tasks.filter(t => !["COMPLETED", "FAILED", "CANCELLED"].includes(t.status)).length },
            { id: "history", label: "Task History", icon: Clock },
            { id: "decision", label: "Decision Monitor", icon: Terminal },
            { id: "emergency", label: "Emergency Control", icon: AlertOctagon },
          ].map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as CoreTab)}
                className={`flex items-center gap-2 px-4 py-2.5 text-xs font-medium border-b-2 transition-all ${
                  isActive
                    ? "border-brand-500 text-brand-400 bg-brand-500/5"
                    : "border-transparent text-gray-400 hover:text-gray-200"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {tab.label}
                {tab.count !== undefined && tab.count > 0 && (
                  <span className="px-1.5 py-0.2 rounded-full bg-brand-500/20 text-brand-400 text-[10px]">
                    {tab.count}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* TAB 1: Central Intelligence */}
      {activeTab === "intelligence" && (
        <div className="space-y-6">
          {/* Quick Submit Prompt */}
          <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 shadow-lg">
            <h3 className="text-sm font-semibold text-white mb-2 flex items-center gap-2">
              <Terminal className="w-4 h-4 text-brand-400" />
              Direct Request to ULTRON Core
            </h3>
            <form onSubmit={handleCreateRequest} className="space-y-3">
              <div className="flex gap-2">
                <input
                  type="text"
                  value={taskInput}
                  onChange={(e) => setTaskInput(e.target.value)}
                  placeholder="Ask a question or instruct ULTRON (e.g. 'What is Stride modeling?', 'Audit system security', 'Delete production files')..."
                  className="flex-1 bg-surface-900 border border-surface-750 rounded-lg px-4 py-2 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-500"
                />
                <button
                  type="submit"
                  disabled={loading || !taskInput.trim()}
                  className="px-4 py-2 bg-brand-600 hover:bg-brand-500 disabled:opacity-50 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 transition"
                >
                  <Play className="w-3.5 h-3.5" /> Submit
                </button>
              </div>
            </form>

            {submissionResult && (
              <div className={`mt-3 p-3 rounded-lg border text-xs ${
                submissionResult.requires_approval
                  ? "bg-purple-950/40 border-purple-800 text-purple-300"
                  : submissionResult.is_simple
                  ? "bg-emerald-950/40 border-emerald-800 text-emerald-300"
                  : "bg-surface-800 border-surface-750 text-gray-300"
              }`}>
                <div className="font-semibold flex items-center gap-2">
                  {submissionResult.requires_approval && <Shield className="w-3.5 h-3.5 text-purple-400" />}
                  {submissionResult.is_simple && <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />}
                  Task #{submissionResult.task_id.slice(0, 8)}: {submissionResult.status}
                </div>
                <div className="text-[11px] mt-1 text-gray-400">{submissionResult.response || submissionResult.message}</div>
              </div>
            )}
          </div>

          {/* Metric Cards */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="bg-surface-850 border border-surface-800 rounded-xl p-4">
              <div className="text-gray-400 text-xs">Active Tasks</div>
              <div className="text-2xl font-bold text-white mt-1">
                {statusData?.active_tasks_count || 0}
              </div>
              <div className="text-[11px] text-brand-400 mt-1">Managed by TaskLifecycle</div>
            </div>

            <div className="bg-surface-850 border border-surface-800 rounded-xl p-4">
              <div className="text-gray-400 text-xs">Reasoning Provider</div>
              <div className="text-xs font-bold text-white mt-2 truncate">
                {statusData?.active_model || "Multi-Provider Dynamic"}
              </div>
              <div className="text-[11px] text-emerald-400 mt-1">Swappable Model Engine</div>
            </div>

            <div className="bg-surface-850 border border-surface-800 rounded-xl p-4">
              <div className="text-gray-400 text-xs">Section 20 Governance</div>
              <div className="text-xs font-bold text-emerald-400 mt-2 flex items-center gap-1">
                <Shield className="w-3.5 h-3.5" /> Enforced (Owner Gate)
              </div>
              <div className="text-[11px] text-gray-400 mt-1">DESTRUCTIVE / EXTERNAL Blocked</div>
            </div>

            <div className="bg-surface-850 border border-surface-800 rounded-xl p-4">
              <div className="text-gray-400 text-xs">Emergency Stop</div>
              <div className={`text-xs font-bold mt-2 flex items-center gap-1 ${
                statusData?.emergency_stop_engaged ? "text-rose-400" : "text-emerald-400"
              }`}>
                <Lock className="w-3.5 h-3.5" />
                {statusData?.emergency_stop_engaged ? "ENGAGED" : "ARMED & READY"}
              </div>
              <div className="text-[11px] text-gray-400 mt-1">Instant Task Revocation</div>
            </div>
          </div>

          {/* Subsystem Health Matrix */}
          <div className="bg-surface-850 border border-surface-800 rounded-xl p-5">
            <h3 className="text-sm font-semibold text-white mb-4 flex items-center gap-2">
              <Activity className="w-4 h-4 text-emerald-400" />
              Integrated Subsystem Matrix
            </h3>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
              {Object.entries(statusData?.subsystem_health || {}).map(([key, val]) => (
                <div key={key} className="bg-surface-900 border border-surface-750 p-3 rounded-lg flex items-center justify-between">
                  <div>
                    <div className="text-xs font-medium text-white capitalize">{key.replace(/_/g, " ")}</div>
                    <div className="text-[10px] text-gray-400">Coordinated by Core</div>
                  </div>
                  <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-950 text-emerald-400 border border-emerald-800">
                    {val}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: Active Tasks */}
      {activeTab === "tasks" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Filter className="w-3.5 h-3.5 text-gray-400" />
              <span className="text-xs text-gray-400">Filter:</span>
              {["ALL", "PLANNING", "WAITING_APPROVAL", "EXECUTING", "BLOCKED"].map((f) => (
                <button
                  key={f}
                  onClick={() => setStatusFilter(f)}
                  className={`px-2.5 py-1 rounded text-[11px] font-medium transition ${
                    statusFilter === f
                      ? "bg-brand-600 text-white"
                      : "bg-surface-800 text-gray-400 hover:text-gray-200"
                  }`}
                >
                  {f}
                </button>
              ))}
            </div>
          </div>

          <div className="bg-surface-850 border border-surface-800 rounded-xl overflow-hidden shadow-lg">
            <table className="w-full text-left text-xs">
              <thead className="bg-surface-900 border-b border-surface-800 text-gray-400 uppercase text-[10px] font-semibold">
                <tr>
                  <th className="py-3 px-4">Task ID</th>
                  <th className="py-3 px-4">Objective</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Priority</th>
                  <th className="py-3 px-4">Current Step</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-800 text-gray-300">
                {tasks.filter(t => !["COMPLETED", "FAILED", "CANCELLED"].includes(t.status)).length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-8 text-center text-gray-500">
                      No active tasks currently running. Submit a prompt from Central Intelligence tab.
                    </td>
                  </tr>
                ) : (
                  tasks
                    .filter(t => !["COMPLETED", "FAILED", "CANCELLED"].includes(t.status))
                    .map((t) => (
                      <tr key={t.id} className="hover:bg-surface-800/40 transition">
                        <td className="py-3 px-4 font-mono text-[11px] text-brand-400 font-semibold">
                          #{t.id.slice(0, 8)}
                        </td>
                        <td className="py-3 px-4 max-w-xs truncate text-white">{t.user_objective}</td>
                        <td className="py-3 px-4">{getStatusBadge(t.status)}</td>
                        <td className="py-3 px-4 text-[11px] text-gray-400">{t.priority}</td>
                        <td className="py-3 px-4 text-[11px] text-gray-400">{t.current_step || "—"}</td>
                        <td className="py-3 px-4 text-right space-x-1.5">
                          <button
                            onClick={() => fetchTaskDetail(t.id)}
                            className="p-1 rounded bg-surface-800 hover:bg-surface-750 text-gray-300"
                            title="Inspect Task"
                          >
                            <Eye className="w-3.5 h-3.5" />
                          </button>
                          {t.status === "BLOCKED" ? (
                            <button
                              onClick={() => handleResume(t.id)}
                              disabled={actionLoading === t.id}
                              className="p-1 rounded bg-emerald-950 text-emerald-400 border border-emerald-800 hover:bg-emerald-900"
                              title="Resume"
                            >
                              <Play className="w-3.5 h-3.5" />
                            </button>
                          ) : (
                            <button
                              onClick={() => handlePause(t.id)}
                              disabled={actionLoading === t.id}
                              className="p-1 rounded bg-amber-950 text-amber-400 border border-amber-800 hover:bg-amber-900"
                              title="Pause"
                            >
                              <Pause className="w-3.5 h-3.5" />
                            </button>
                          )}
                          <button
                            onClick={() => handleCancel(t.id)}
                            disabled={actionLoading === t.id}
                            className="p-1 rounded bg-rose-950 text-rose-400 border border-rose-800 hover:bg-rose-900"
                            title="Cancel"
                          >
                            <XCircle className="w-3.5 h-3.5" />
                          </button>
                        </td>
                      </tr>
                    ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 3: Task History */}
      {activeTab === "history" && (
        <div className="bg-surface-850 border border-surface-800 rounded-xl overflow-hidden shadow-lg">
          <table className="w-full text-left text-xs">
            <thead className="bg-surface-900 border-b border-surface-800 text-gray-400 uppercase text-[10px] font-semibold">
              <tr>
                <th className="py-3 px-4">Task ID</th>
                <th className="py-3 px-4">Objective</th>
                <th className="py-3 px-4">Final Status</th>
                <th className="py-3 px-4">Errors / Recovery</th>
                <th className="py-3 px-4">Created</th>
                <th className="py-3 px-4 text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-surface-800 text-gray-300">
              {tasks.filter(t => ["COMPLETED", "FAILED", "CANCELLED"].includes(t.status)).length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-gray-500">
                    No historical tasks recorded yet.
                  </td>
                </tr>
              ) : (
                tasks
                  .filter(t => ["COMPLETED", "FAILED", "CANCELLED"].includes(t.status))
                  .map((t) => (
                    <tr key={t.id} className="hover:bg-surface-800/40 transition">
                      <td className="py-3 px-4 font-mono text-[11px] text-gray-400">
                        #{t.id.slice(0, 8)}
                      </td>
                      <td className="py-3 px-4 max-w-sm truncate text-white">{t.user_objective}</td>
                      <td className="py-3 px-4">{getStatusBadge(t.status)}</td>
                      <td className="py-3 px-4 text-[11px] text-gray-400">
                        {t.errors?.length || 0} errors ({t.recovery_attempts || 0} retries)
                      </td>
                      <td className="py-3 px-4 text-[11px] text-gray-400">
                        {t.created_at ? new Date(t.created_at).toLocaleTimeString() : "—"}
                      </td>
                      <td className="py-3 px-4 text-right">
                        <button
                          onClick={() => fetchTaskDetail(t.id)}
                          className="px-2.5 py-1 rounded bg-surface-800 hover:bg-surface-750 text-gray-300 text-[11px]"
                        >
                          View Plan
                        </button>
                      </td>
                    </tr>
                  ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* TAB 4: Decision Monitor */}
      {activeTab === "decision" && (
        <div className="space-y-6">
          {selectedTask ? (
            <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 space-y-4">
              <div className="flex items-center justify-between border-b border-surface-800 pb-3">
                <div>
                  <div className="text-xs text-brand-400 font-mono">Task #{selectedTask.id}</div>
                  <h3 className="text-base font-bold text-white mt-0.5">{selectedTask.user_objective}</h3>
                </div>
                <div>{getStatusBadge(selectedTask.status)}</div>
              </div>

              {/* Objectives Breakdown */}
              <div>
                <h4 className="text-xs font-semibold text-gray-300 uppercase tracking-wider mb-2">Structured Objectives</h4>
                <div className="space-y-2">
                  {selectedTask.objectives?.map((obj) => (
                    <div key={obj.id} className="bg-surface-900 border border-surface-750 p-3 rounded-lg text-xs space-y-1">
                      <div className="font-semibold text-white">{obj.text}</div>
                      <div className="text-gray-400 text-[11px]">Expected: {obj.expected_result}</div>
                      {obj.constraints?.length > 0 && (
                        <div className="text-[10px] text-amber-400">Constraints: {obj.constraints.join(", ")}</div>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              {/* Execution Results */}
              {selectedTask.execution_results?.length > 0 && (
                <div>
                  <h4 className="text-xs font-semibold text-gray-300 uppercase tracking-wider mb-2">Execution Results</h4>
                  <pre className="bg-surface-950 p-3 rounded-lg text-[11px] text-emerald-400 font-mono overflow-x-auto">
                    {JSON.stringify(selectedTask.execution_results, null, 2)}
                  </pre>
                </div>
              )}

              {/* Errors If Any */}
              {selectedTask.errors?.length > 0 && (
                <div>
                  <h4 className="text-xs font-semibold text-rose-400 uppercase tracking-wider mb-2">Captured Errors & Recovery</h4>
                  <pre className="bg-rose-950/20 border border-rose-900 p-3 rounded-lg text-[11px] text-rose-300 font-mono overflow-x-auto">
                    {JSON.stringify(selectedTask.errors, null, 2)}
                  </pre>
                </div>
              )}

              <div className="rounded-lg border border-surface-750 bg-surface-900 p-3">
                <h4 className="text-xs font-semibold text-gray-300 uppercase tracking-wider mb-2">Verification Evidence</h4>
                {selectedTask.verification_evidence ? (
                  <pre className="whitespace-pre-wrap break-words text-[11px] text-cyan-200">{selectedTask.verification_evidence}</pre>
                ) : (
                  <p className="text-[11px] text-gray-500">No verification evidence has been recorded for this task.</p>
                )}
              </div>
            </div>
          ) : (
            <div className="bg-surface-850 border border-surface-800 rounded-xl p-12 text-center text-gray-500 text-xs">
              Select a task from Active Tasks or Task History to inspect decision flows and objective breakdowns.
            </div>
          )}
        </div>
      )}

      {/* TAB 5: Emergency Control */}
      {activeTab === "emergency" && (
        <div className="bg-surface-850 border border-rose-900/60 rounded-xl p-6 shadow-xl space-y-6">
          <div className="flex items-center gap-3 text-rose-400">
            <Flame className="w-6 h-6" />
            <div>
              <h3 className="text-base font-bold text-white">Emergency Stop & Immediate Task Revocation</h3>
              <p className="text-xs text-gray-400">
                Instantly aborts in-flight operations, cancels pending tool dispatches, and locks down the Core.
              </p>
            </div>
          </div>

          <div className="p-4 rounded-lg bg-rose-950/30 border border-rose-900 text-xs text-rose-300 space-y-2">
            <div className="font-bold flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4" /> Section 20 Safety Invariant
            </div>
            <p className="text-[11px] text-gray-400">
              Triggering emergency stop cancels all executing and waiting tasks, revokes temporary tool tokens,
              and flags the state in the immutable audit log.
            </p>
          </div>

          <div className="pt-2">
            <button
              onClick={() => {
                tasks.forEach(t => {
                  if (!["COMPLETED", "FAILED", "CANCELLED"].includes(t.status)) {
                    handleEmergencyStop(t.id);
                  }
                });
              }}
              className="px-6 py-3 bg-rose-600 hover:bg-rose-700 text-white font-bold rounded-lg text-xs tracking-wider uppercase flex items-center gap-2 shadow-lg shadow-rose-600/30 transition"
            >
              <AlertOctagon className="w-4 h-4" /> Trigger System-Wide Emergency Halt
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
