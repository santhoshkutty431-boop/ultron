"use client";

import React, { useEffect, useState } from "react";
import {
  Bot,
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
  GitBranch,
  Flame,
  ArrowRight,
  Filter,
  Eye,
  AlertOctagon,
  Users,
  Code,
  Search,
  Database,
  Video,
  Server,
  FileText,
  ListTodo,
} from "lucide-react";

type AgentTab = "supervisor" | "specialists" | "missions" | "graph" | "watchdog";

interface MissionItem {
  id: string;
  task_id: string;
  user_objective: string;
  status: string;
  current_phase: string;
  assigned_specialists: string[];
  created_at: string | null;
}

interface MissionDetail extends MissionItem {
  interpreted_objective: string | null;
  mission_plan: Array<{
    step_id: string;
    name: string;
    assigned_agent: string;
    action: string;
    status: string;
  }>;
  final_report: string | null;
  progress_entries: Array<{
    id: string;
    task_id: string;
    agent: string;
    status: string;
    planned: string;
    completed: string | null;
    evidence: string | null;
    timestamp: string | null;
  }>;
}

interface SpecialistItem {
  agent_id: string;
  agent_name: string;
  description: string;
  domain: string;
  version: string;
  system_instructions: string;
  allowed_skills: string[];
  allowed_tools: string[];
  permissions: string[];
  risk_ceiling: string;
  maximum_token_budget: number;
  is_active: boolean;
  health_status: string;
}

export default function SuperAgentRuntimeView() {
  const [activeTab, setActiveTab] = useState<AgentTab>("supervisor");
  const [missions, setMissions] = useState<MissionItem[]>([]);
  const [selectedMission, setSelectedMission] = useState<MissionDetail | null>(null);
  const [specialists, setSpecialists] = useState<SpecialistItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [promptInput, setPromptInput] = useState("");
  const [missionResult, setMissionResult] = useState<any>(null);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [emergencyAlert, setEmergencyAlert] = useState<string | null>(null);

  const fetchMissions = async () => {
    try {
      const res = await fetch("/api/v1/agent_runtime/missions");
      if (res.ok) {
        const data = await res.json();
        setMissions(data);
      }
    } catch (e) {
      console.warn("Could not load missions", e);
    }
  };

  const fetchSpecialists = async () => {
    try {
      const res = await fetch("/api/v1/agent_runtime/specialists");
      if (res.ok) {
        const data = await res.json();
        setSpecialists(data);
      }
    } catch (e) {
      console.warn("Could not load specialists", e);
    }
  };

  const fetchMissionDetail = async (missionId: string) => {
    try {
      const res = await fetch(`/api/v1/agent_runtime/missions/${missionId}`);
      if (res.ok) {
        const data = await res.json();
        setSelectedMission(data);
        setActiveTab("missions");
      }
    } catch (e) {
      console.warn("Could not load mission detail", e);
    }
  };

  useEffect(() => {
    fetchMissions();
    fetchSpecialists();
    const interval = setInterval(() => {
      fetchMissions();
      fetchSpecialists();
    }, 6000);
    return () => clearInterval(interval);
  }, []);

  const handleStartMission = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!promptInput.trim()) return;
    setLoading(true);
    setMissionResult(null);
    try {
      const res = await fetch("/api/v1/agent_runtime/missions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_objective: promptInput }),
      });
      if (res.ok) {
        const data = await res.json();
        setMissionResult(data);
        setPromptInput("");
        fetchMissions();
      }
    } finally {
      setLoading(false);
    }
  };

  const handlePause = async (id: string) => {
    setActionLoading(id);
    try {
      await fetch(`/api/v1/agent_runtime/missions/${id}/pause`, { method: "POST" });
      fetchMissions();
    } finally {
      setActionLoading(null);
    }
  };

  const handleResume = async (id: string) => {
    setActionLoading(id);
    try {
      await fetch(`/api/v1/agent_runtime/missions/${id}/resume`, { method: "POST" });
      fetchMissions();
    } finally {
      setActionLoading(null);
    }
  };

  const handleCancel = async (id: string) => {
    setActionLoading(id);
    try {
      await fetch(`/api/v1/agent_runtime/missions/${id}/cancel`, { method: "POST" });
      fetchMissions();
    } finally {
      setActionLoading(null);
    }
  };

  const handleGlobalStop = async () => {
    try {
      const res = await fetch("/api/v1/agent_runtime/emergency-stop", { method: "POST" });
      if (res.ok) {
        setEmergencyAlert("GLOBAL EMERGENCY STOP ACTIVATED. All agent runtime dispatches halted.");
        fetchMissions();
      }
    } catch (e) {
      console.warn("Global stop failed", e);
    }
  };

  const handleResetStop = async () => {
    try {
      const res = await fetch("/api/v1/agent_runtime/emergency-stop/reset", { method: "POST" });
      if (res.ok) {
        setEmergencyAlert(null);
      }
    } catch (e) {
      console.warn("Reset stop failed", e);
    }
  };

  const getDomainIcon = (dom: string) => {
    switch (dom) {
      case "software_engineering": return <Code className="w-4 h-4 text-cyan-400" />;
      case "research_analysis": return <Search className="w-4 h-4 text-blue-400" />;
      case "data_science": return <Database className="w-4 h-4 text-emerald-400" />;
      case "creative_media": return <Video className="w-4 h-4 text-purple-400" />;
      case "system_admin": return <Server className="w-4 h-4 text-amber-400" />;
      case "security_analysis": return <Shield className="w-4 h-4 text-rose-400" />;
      case "documentation_communication": return <FileText className="w-4 h-4 text-indigo-400" />;
      default: return <ListTodo className="w-4 h-4 text-gray-400" />;
    }
  };

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="bg-gradient-to-r from-surface-850 via-surface-900 to-surface-850 border border-surface-800 rounded-xl p-6 shadow-xl relative overflow-hidden">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-lg bg-brand-500/10 border border-brand-500/20 text-brand-400">
                <Bot className="w-6 h-6" />
              </div>
              <div>
                <h2 className="text-xl font-bold text-white tracking-tight flex items-center gap-2">
                  LangGraph Super Agent Runtime
                  <span className="text-xs px-2 py-0.5 rounded bg-brand-600/30 text-brand-400 border border-brand-500/30 font-medium">
                    Stage 7
                  </span>
                </h2>
                <p className="text-xs text-gray-400">
                  Stateful Graph Reasoning • 8 Specialist Agents • Guardian Gate • Watchdog Monitoring • Quality Verification
                </p>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={() => { fetchMissions(); fetchSpecialists(); }}
              className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-surface-800 hover:bg-surface-750 text-gray-300 text-xs transition"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Refresh
            </button>
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-emerald-950/60 border border-emerald-800 text-emerald-400 text-xs font-medium">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              Supervisor Online
            </div>
          </div>
        </div>

        {/* Global Emergency Alert Banner */}
        {emergencyAlert && (
          <div className="mt-4 p-3 rounded-lg bg-rose-950/80 border border-rose-800 text-rose-300 text-xs flex items-center justify-between">
            <div className="flex items-center gap-2 font-bold">
              <AlertTriangle className="w-4 h-4 text-rose-400" />
              {emergencyAlert}
            </div>
            <button
              onClick={handleResetStop}
              className="px-3 py-1 bg-rose-600 hover:bg-rose-500 text-white rounded text-[11px] font-bold"
            >
              Reset Halt
            </button>
          </div>
        )}

        {/* Tab Navigation */}
        <div className="flex border-b border-surface-800 mt-6 gap-2">
          {[
            { id: "supervisor", label: "Central Supervisor", icon: Bot },
            { id: "specialists", label: "Specialist Registry", icon: Users, count: specialists.length },
            { id: "missions", label: "Mission Ledger", icon: Activity, count: missions.length },
            { id: "graph", label: "Execution Graph", icon: GitBranch },
            { id: "watchdog", label: "Guardian & Watchdog", icon: Shield },
          ].map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as AgentTab)}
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

      {/* TAB 1: Central Supervisor */}
      {activeTab === "supervisor" && (
        <div className="space-y-6">
          {/* Mission Dispatch Terminal */}
          <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 shadow-lg">
            <h3 className="text-sm font-semibold text-white mb-2 flex items-center gap-2">
              <Terminal className="w-4 h-4 text-brand-400" />
              Dispatch Super Agent Mission
            </h3>
            <form onSubmit={handleStartMission} className="space-y-3">
              <div className="flex gap-2">
                <input
                  type="text"
                  value={promptInput}
                  onChange={(e) => setPromptInput(e.target.value)}
                  placeholder="Instruct the Super Agent (e.g. 'Build a secure authentication microservice', 'Audit network security', 'Render episode 01 teaser')..."
                  className="flex-1 bg-surface-900 border border-surface-750 rounded-lg px-4 py-2 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-500"
                />
                <button
                  type="submit"
                  disabled={loading || !promptInput.trim()}
                  className="px-4 py-2 bg-brand-600 hover:bg-brand-500 disabled:opacity-50 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 transition"
                >
                  <Play className="w-3.5 h-3.5" /> Execute Graph
                </button>
              </div>
            </form>

            {missionResult && (
              <div className="mt-3 p-3 rounded-lg bg-surface-900 border border-surface-750 text-xs text-gray-300 space-y-1">
                <div className="font-semibold text-brand-400 flex items-center justify-between">
                  <span>Mission #{missionResult.mission_id} [{missionResult.status}]</span>
                  <span className="text-emerald-400 font-mono text-[11px]">{missionResult.quality_verdict}</span>
                </div>
                <div className="text-[11px] text-gray-400 font-mono">
                  Assigned Specialists: {missionResult.assigned_specialists?.join(", ") || "None"} • Guardian: {missionResult.guardian_verdict}
                </div>
              </div>
            )}
          </div>

          {/* Quick Metrics */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="bg-surface-850 border border-surface-800 rounded-xl p-4">
              <div className="text-gray-400 text-xs">Active Specialists</div>
              <div className="text-2xl font-bold text-white mt-1">{specialists.filter(s => s.is_active).length}</div>
              <div className="text-[11px] text-brand-400 mt-1">Across 8 Core Domains</div>
            </div>

            <div className="bg-surface-850 border border-surface-800 rounded-xl p-4">
              <div className="text-gray-400 text-xs">Total Missions</div>
              <div className="text-2xl font-bold text-white mt-1">{missions.length}</div>
              <div className="text-[11px] text-emerald-400 mt-1">Operational Ledger</div>
            </div>

            <div className="bg-surface-850 border border-surface-800 rounded-xl p-4">
              <div className="text-gray-400 text-xs">Guardian Status</div>
              <div className="text-xs font-bold text-emerald-400 mt-2 flex items-center gap-1">
                <Shield className="w-3.5 h-3.5" /> Enforcing Section 20
              </div>
              <div className="text-[11px] text-gray-400 mt-1">Zero Unauthorized Escalation</div>
            </div>

            <div className="bg-surface-850 border border-surface-800 rounded-xl p-4">
              <div className="text-gray-400 text-xs">Watchdog Health</div>
              <div className="text-xs font-bold text-emerald-400 mt-2 flex items-center gap-1">
                <Activity className="w-3.5 h-3.5" /> HEALTHY (0 Stalls)
              </div>
              <div className="text-[11px] text-gray-400 mt-1">Loop Limit: 25 Cycles</div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: Specialist Registry */}
      {activeTab === "specialists" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {specialists.map((sp) => (
            <div key={sp.agent_id} className="bg-surface-850 border border-surface-800 rounded-xl p-5 shadow-lg space-y-3">
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-3">
                  <div className="p-2 rounded-lg bg-surface-900 border border-surface-750">
                    {getDomainIcon(sp.domain)}
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-white">{sp.agent_name}</h4>
                    <div className="text-[11px] text-gray-400 font-mono">{sp.domain} • v{sp.version}</div>
                  </div>
                </div>
                <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-950 text-emerald-400 border border-emerald-800">
                  {sp.health_status}
                </span>
              </div>

              <p className="text-xs text-gray-300 leading-relaxed">{sp.description}</p>

              <div className="pt-2 border-t border-surface-800 flex flex-wrap gap-2 text-[10px] text-gray-400">
                <span className="bg-surface-900 px-2 py-0.5 rounded border border-surface-750">Ceiling: {sp.risk_ceiling}</span>
                <span className="bg-surface-900 px-2 py-0.5 rounded border border-surface-750">Budget: {sp.maximum_token_budget} tokens</span>
                <span className="bg-surface-900 px-2 py-0.5 rounded border border-surface-750">Perms: {sp.permissions.join(", ")}</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* TAB 3: Mission Ledger */}
      {activeTab === "missions" && (
        <div className="space-y-4">
          <div className="bg-surface-850 border border-surface-800 rounded-xl overflow-hidden shadow-lg">
            <table className="w-full text-left text-xs">
              <thead className="bg-surface-900 border-b border-surface-800 text-gray-400 uppercase text-[10px] font-semibold">
                <tr>
                  <th className="py-3 px-4">Mission ID</th>
                  <th className="py-3 px-4">Objective</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Phase</th>
                  <th className="py-3 px-4">Assigned Agents</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-800 text-gray-300">
                {missions.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-8 text-center text-gray-500">
                      No active or historical missions recorded. Start one in Central Supervisor.
                    </td>
                  </tr>
                ) : (
                  missions.map((m) => (
                    <tr key={m.id} className="hover:bg-surface-800/40 transition">
                      <td className="py-3 px-4 font-mono text-[11px] text-brand-400 font-semibold">
                        #{m.id.slice(0, 10)}
                      </td>
                      <td className="py-3 px-4 max-w-xs truncate text-white">{m.user_objective}</td>
                      <td className="py-3 px-4">
                        <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-950 text-emerald-400 border border-emerald-800">
                          {m.status}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-[11px] text-gray-400">{m.current_phase}</td>
                      <td className="py-3 px-4 text-[11px] text-gray-400">{m.assigned_specialists?.join(", ") || "None"}</td>
                      <td className="py-3 px-4 text-right space-x-1.5">
                        <button
                          onClick={() => fetchMissionDetail(m.id)}
                          className="p-1 rounded bg-surface-800 hover:bg-surface-750 text-gray-300"
                          title="Inspect Mission"
                        >
                          <Eye className="w-3.5 h-3.5" />
                        </button>
                        {m.status === "PAUSED" ? (
                          <button
                            onClick={() => handleResume(m.id)}
                            disabled={actionLoading === m.id}
                            className="p-1 rounded bg-emerald-950 text-emerald-400 border border-emerald-800"
                            title="Resume"
                          >
                            <Play className="w-3.5 h-3.5" />
                          </button>
                        ) : (
                          <button
                            onClick={() => handlePause(m.id)}
                            disabled={actionLoading === m.id}
                            className="p-1 rounded bg-amber-950 text-amber-400 border border-amber-800"
                            title="Pause"
                          >
                            <Pause className="w-3.5 h-3.5" />
                          </button>
                        )}
                        <button
                          onClick={() => handleCancel(m.id)}
                          disabled={actionLoading === m.id}
                          className="p-1 rounded bg-rose-950 text-rose-400 border border-rose-800"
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

          {/* Selected Mission Drawer */}
          {selectedMission && (
            <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 space-y-4">
              <div className="flex items-center justify-between border-b border-surface-800 pb-3">
                <div>
                  <h4 className="text-sm font-bold text-white">Mission #{selectedMission.id}</h4>
                  <div className="text-xs text-gray-400 mt-0.5">{selectedMission.user_objective}</div>
                </div>
                <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-950 text-emerald-400 border border-emerald-800">
                  {selectedMission.status}
                </span>
              </div>

              {selectedMission.final_report && (
                <div>
                  <h5 className="text-xs font-semibold text-gray-300 mb-1">Final Verified Report</h5>
                  <pre className="bg-surface-950 p-3 rounded-lg text-xs text-emerald-300 font-mono whitespace-pre-wrap">
                    {selectedMission.final_report}
                  </pre>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* TAB 4: Live Execution Graph */}
      {activeTab === "graph" && (
        <div className="bg-surface-850 border border-surface-800 rounded-xl p-6 shadow-xl space-y-6">
          <div>
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <GitBranch className="w-4 h-4 text-brand-400" />
              LangGraph StateGraph Workflow Trace
            </h3>
            <p className="text-xs text-gray-400">
              Stateful execution nodes with conditional routing, Guardian gating, and Quality Controller outcome verification.
            </p>
          </div>

          <div className="bg-surface-950 border border-surface-800 rounded-xl p-6 overflow-x-auto flex justify-center">
            <svg width="880" height="260" viewBox="0 0 880 260" className="text-xs">
              <defs>
                <marker id="arr" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                  <path d="M 0 0 L 10 5 L 0 10 z" fill="#6366f1" />
                </marker>
                <marker id="arr-g" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                  <path d="M 0 0 L 10 5 L 0 10 z" fill="#10b981" />
                </marker>
              </defs>

              <rect x="20" y="100" width="80" height="40" rx="8" fill="#1e1b4b" stroke="#6366f1" strokeWidth="2" />
              <text x="60" y="125" fill="#ffffff" textAnchor="middle" fontWeight="bold">START</text>

              <line x1="100" y1="120" x2="140" y2="120" stroke="#6366f1" strokeWidth="2" markerEnd="url(#arr)" />

              <rect x="140" y="90" width="100" height="60" rx="8" fill="#0f172a" stroke="#38bdf8" strokeWidth="2" />
              <text x="190" y="115" fill="#38bdf8" textAnchor="middle" fontWeight="bold">Understand</text>
              <text x="190" y="132" fill="#94a3b8" textAnchor="middle" fontSize="10">Complexity & Fast Path</text>

              <line x1="240" y1="120" x2="280" y2="120" stroke="#6366f1" strokeWidth="2" markerEnd="url(#arr)" />

              <rect x="280" y="90" width="90" height="60" rx="8" fill="#1e293b" stroke="#64748b" strokeWidth="1.5" />
              <text x="325" y="115" fill="#ffffff" textAnchor="middle" fontWeight="bold">Plan</text>
              <text x="325" y="132" fill="#94a3b8" textAnchor="middle" fontSize="10">Specialists</text>

              <line x1="370" y1="120" x2="410" y2="120" stroke="#6366f1" strokeWidth="2" markerEnd="url(#arr)" />

              <rect x="410" y="90" width="100" height="60" rx="8" fill="#1e293b" stroke="#f59e0b" strokeWidth="2" />
              <text x="460" y="115" fill="#f59e0b" textAnchor="middle" fontWeight="bold">Guardian</text>
              <text x="460" y="132" fill="#94a3b8" textAnchor="middle" fontSize="10">Section 20 Gate</text>

              <line x1="510" y1="120" x2="550" y2="120" stroke="#6366f1" strokeWidth="2" markerEnd="url(#arr)" />

              <rect x="550" y="90" width="90" height="60" rx="8" fill="#1e293b" stroke="#64748b" strokeWidth="1.5" />
              <text x="595" y="115" fill="#ffffff" textAnchor="middle" fontWeight="bold">Delegate</text>
              <text x="595" y="132" fill="#94a3b8" textAnchor="middle" fontSize="10">Execute Tasks</text>

              <line x1="640" y1="120" x2="680" y2="120" stroke="#6366f1" strokeWidth="2" markerEnd="url(#arr)" />

              <rect x="680" y="90" width="100" height="60" rx="8" fill="#064e3b" stroke="#10b981" strokeWidth="2" />
              <text x="730" y="115" fill="#10b981" textAnchor="middle" fontWeight="bold">Quality Verify</text>
              <text x="730" y="132" fill="#a7f3d0" textAnchor="middle" fontSize="10">Evidence Check</text>

              <line x1="780" y1="120" x2="820" y2="120" stroke="#10b981" strokeWidth="2" markerEnd="url(#arr-g)" />

              <rect x="820" y="100" width="50" height="40" rx="8" fill="#064e3b" stroke="#10b981" strokeWidth="2" />
              <text x="845" y="125" fill="#a7f3d0" textAnchor="middle" fontWeight="bold">END</text>
            </svg>
          </div>
        </div>
      )}

      {/* TAB 5: Guardian & Watchdog */}
      {activeTab === "watchdog" && (
        <div className="bg-surface-850 border border-surface-800 rounded-xl p-6 shadow-xl space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <Shield className="w-5 h-5 text-brand-400" />
                Guardian Policy & Watchdog Health Matrix
              </h3>
              <p className="text-xs text-gray-400">
                Independent control services operating outside LLM agent authority.
              </p>
            </div>
            <button
              onClick={handleGlobalStop}
              className="px-4 py-2 bg-rose-600 hover:bg-rose-700 text-white font-bold rounded-lg text-xs flex items-center gap-1.5 transition"
            >
              <AlertOctagon className="w-4 h-4" /> Global Emergency Stop
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-surface-900 border border-surface-750 p-4 rounded-xl space-y-2">
              <h4 className="text-xs font-bold text-amber-400 uppercase tracking-wider">Guardian Rules</h4>
              <ul className="text-xs text-gray-300 space-y-1 list-disc pl-4">
                <li>Destructive actions (delete, wipe, drop) strictly require human authorization.</li>
                <li>External publishing and financial actions require owner authorization.</li>
                <li>Specialist agents cannot approve their own high-risk actions.</li>
                <li>Untrusted external content cannot alter system permissions.</li>
              </ul>
            </div>

            <div className="bg-surface-900 border border-surface-750 p-4 rounded-xl space-y-2">
              <h4 className="text-xs font-bold text-emerald-400 uppercase tracking-wider">Watchdog Invariants</h4>
              <ul className="text-xs text-gray-300 space-y-1 list-disc pl-4">
                <li>Graph cycle limit: Max 25 steps (prevents infinite recursive loops).</li>
                <li>Retry exhaustion limit: Max 3 consecutive retries before halt.</li>
                <li>Budget enforcement: 64,000 max token ceiling per mission.</li>
                <li>Repetitive action detection: Triggers replan if 3 identical steps repeat.</li>
              </ul>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
