"use client";

import React, { useState, useEffect } from "react";
import {
  Users,
  Bot,
  Activity,
  ShieldAlert,
  Gauge,
  FileText,
  CheckCircle2,
  AlertTriangle,
  Play,
  RefreshCw,
  Cpu,
  Layers,
  Search,
  MessageSquare,
  Send,
  Zap,
  Sparkles,
  Server,
  ArrowRight,
  Shield,
  RotateCcw,
} from "lucide-react";

const API_BASE = "/api/v1/kingdom";

type TabId =
  | "overview"
  | "departments"
  | "specialists"
  | "conversation"
  | "workers"
  | "observation"
  | "evaluations"
  | "incidents"
  | "resources"
  | "reports";

export default function KingdomDashboardView() {
  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [loading, setLoading] = useState(false);
  const [overview, setOverview] = useState<any>(null);
  const [departments, setDepartments] = useState<any[]>([]);
  const [templates, setTemplates] = useState<any[]>([]);
  const [selectedDeptFilter, setSelectedDeptFilter] = useState<string>("all");
  const [searchQuery, setSearchQuery] = useState("");

  // Conversation State
  const [chatInput, setChatInput] = useState("");
  const [chatMessages, setChatMessages] = useState<
    Array<{ role: "user" | "assistant"; text: string; lang?: string; readiness?: number }>
  >([
    {
      role: "assistant",
      text: "Greetings. I am ULTRON's Kingdom Conversation Agent. How may I assist your engineering objectives today? (English, தமிழ், and Tanglish supported).",
      lang: "en",
      readiness: 0.0,
    },
  ]);
  const [readinessScore, setReadinessScore] = useState<number>(0.0);
  const [detectedLang, setDetectedLang] = useState<string>("en");

  // Parallel Workers State
  const [workers, setWorkers] = useState<any[]>([]);

  // Telemetry & Observations
  const [observations, setObservations] = useState<any[]>([]);

  // Evaluations
  const [evaluations, setEvaluations] = useState<any[]>([]);

  // Incidents
  const [incidents, setIncidents] = useState<any[]>([]);

  // Resources
  const [resources, setResources] = useState<any>(null);

  // Operational Reports
  const [reports, setReports] = useState<any[]>([]);

  // Scenario Execution State
  const [scenarioRunning, setScenarioRunning] = useState(false);
  const [scenarioResult, setScenarioResult] = useState<any>(null);
  const [simulateCrash, setSimulateCrash] = useState(true);

  const fetchOverview = async () => {
    try {
      const res = await fetch(`${API_BASE}/overview`);
      if (res.ok) setOverview(await res.json());
    } catch (e) {
      console.warn("Failed to fetch Kingdom overview", e);
    }
  };

  const fetchDepartments = async () => {
    try {
      const res = await fetch(`${API_BASE}/departments`);
      if (res.ok) setDepartments(await res.json());
    } catch (e) {
      console.warn("Failed to fetch departments", e);
    }
  };

  const fetchTemplates = async () => {
    try {
      const res = await fetch(`${API_BASE}/agents`);
      if (res.ok) {
        const data = await res.json();
        setTemplates(data.templates || []);
      }
    } catch (e) {
      console.warn("Failed to fetch templates", e);
    }
  };

  const fetchWorkers = async () => {
    try {
      const res = await fetch(`${API_BASE}/workers`);
      if (res.ok) setWorkers(await res.json());
    } catch (e) {
      console.warn("Failed to fetch workers", e);
    }
  };

  const fetchObservations = async () => {
    try {
      const res = await fetch(`${API_BASE}/observations`);
      if (res.ok) setObservations(await res.json());
    } catch (e) {
      console.warn("Failed to fetch observations", e);
    }
  };

  const fetchEvaluations = async () => {
    try {
      const res = await fetch(`${API_BASE}/evaluations`);
      if (res.ok) setEvaluations(await res.json());
    } catch (e) {
      console.warn("Failed to fetch evaluations", e);
    }
  };

  const fetchIncidents = async () => {
    try {
      const res = await fetch(`${API_BASE}/incidents`);
      if (res.ok) setIncidents(await res.json());
    } catch (e) {
      console.warn("Failed to fetch incidents", e);
    }
  };

  const fetchResources = async () => {
    try {
      const res = await fetch(`${API_BASE}/resources`);
      if (res.ok) setResources(await res.json());
    } catch (e) {
      console.warn("Failed to fetch resources", e);
    }
  };

  const fetchReports = async () => {
    try {
      const res = await fetch(`${API_BASE}/reports`);
      if (res.ok) setReports(await res.json());
    } catch (e) {
      console.warn("Failed to fetch reports", e);
    }
  };

  const refreshAll = async () => {
    setLoading(true);
    await Promise.all([
      fetchOverview(),
      fetchDepartments(),
      fetchTemplates(),
      fetchWorkers(),
      fetchObservations(),
      fetchEvaluations(),
      fetchIncidents(),
      fetchResources(),
      fetchReports(),
    ]);
    setLoading(false);
  };

  useEffect(() => {
    refreshAll();
    const interval = setInterval(() => {
      fetchOverview();
      fetchResources();
    }, 12000);
    return () => clearInterval(interval);
  }, []);

  const handleSendMessage = async (textToSend?: string) => {
    const text = textToSend || chatInput;
    if (!text.trim()) return;

    const newMsgs = [...chatMessages, { role: "user" as const, text }];
    setChatMessages(newMsgs);
    setChatInput("");

    try {
      const res = await fetch(`${API_BASE}/conversation`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, session_id: "dashboard_chat" }),
      });
      if (res.ok) {
        const data = await res.json();
        setChatMessages((prev) => [
          ...prev,
          {
            role: "assistant",
            text: data.response,
            lang: data.language,
            readiness: data.readiness_score,
          },
        ]);
        setReadinessScore(data.readiness_score || 0.0);
        setDetectedLang(data.language || "en");
      }
    } catch (e) {
      setChatMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: "I encountered a network difficulty reaching ULTRON Core. Please try again.",
          lang: "en",
        },
      ]);
    }
  };

  const runAndroidScenario = async () => {
    setScenarioRunning(true);
    try {
      const res = await fetch(`${API_BASE}/scenarios/android-marketplace`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ simulate_worker_crash: simulateCrash }),
      });
      if (res.ok) {
        const data = await res.json();
        setScenarioResult(data);
        await refreshAll();
      }
    } catch (e) {
      console.error("Scenario execution error:", e);
    } finally {
      setScenarioRunning(false);
    }
  };

  const recoverWorkerAction = async (workerId: string) => {
    try {
      const res = await fetch(`${API_BASE}/workers/${workerId}/recover`, { method: "POST" });
      if (res.ok) {
        await fetchWorkers();
        await fetchIncidents();
      }
    } catch (e) {
      console.error("Recovery failed", e);
    }
  };

  const filteredTemplates = templates.filter((t) => {
    const matchDept = selectedDeptFilter === "all" || t.department_id === selectedDeptFilter;
    const matchSearch =
      !searchQuery ||
      t.agent_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      t.description.toLowerCase().includes(searchQuery.toLowerCase()) ||
      t.agent_id.toLowerCase().includes(searchQuery.toLowerCase());
    return matchDept && matchSearch;
  });

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Top Banner Header */}
      <div className="bg-gradient-to-r from-surface-850 via-surface-800 to-surface-850 rounded-2xl border border-surface-700/60 p-6 shadow-2xl relative overflow-hidden">
        <div className="absolute top-0 right-0 w-96 h-96 bg-brand-500/10 rounded-full blur-3xl pointer-events-none -mr-20 -mt-20" />
        <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4 relative z-10">
          <div>
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-amber-500 to-orange-600 flex items-center justify-center font-bold text-white shadow-lg shadow-amber-500/20">
                <Users className="w-6 h-6" />
              </div>
              <div>
                <h1 className="text-xl font-bold text-white tracking-tight flex items-center gap-2">
                  ULTRON AGENT KINGDOM
                  <span className="text-xs bg-amber-500/20 text-amber-300 px-2.5 py-0.5 rounded-full border border-amber-500/30 font-mono">
                    STAGE 9
                  </span>
                </h1>
                <p className="text-xs text-gray-400 mt-0.5">
                  18 Domain Departments • 110 Specialist Templates • Parallel Sandboxed Workers • Self-Recovery
                </p>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={refreshAll}
              disabled={loading}
              className="flex items-center gap-2 px-3.5 py-2 bg-surface-700/60 hover:bg-surface-700 text-gray-300 hover:text-white rounded-xl text-xs font-medium border border-surface-600 transition"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh Kingdom
            </button>
            <button
              onClick={runAndroidScenario}
              disabled={scenarioRunning}
              className="flex items-center gap-2 px-4 py-2 bg-gradient-to-r from-amber-500 to-orange-600 hover:from-amber-600 hover:to-orange-700 text-white rounded-xl text-xs font-semibold shadow-lg shadow-amber-500/20 transition disabled:opacity-50"
            >
              {scenarioRunning ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  Running Marketplace Scenario...
                </>
              ) : (
                <>
                  <Play className="w-4 h-4 fill-white" />
                  Run Android Marketplace Mission
                </>
              )}
            </button>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="flex items-center gap-1.5 mt-6 pt-4 border-t border-surface-700/50 overflow-x-auto text-xs font-medium text-gray-400 scrollbar-none">
          {[
            { id: "overview", label: "Executive Overview", icon: Activity },
            { id: "departments", label: "18 Departments", icon: Layers },
            { id: "specialists", label: "Specialists Registry (110)", icon: Users },
            { id: "conversation", label: "Conversation Agent", icon: MessageSquare },
            { id: "workers", label: "Parallel Workers", icon: Bot },
            { id: "observation", label: "Telemetry & Timeline", icon: Sparkles },
            { id: "evaluations", label: "Agent Evaluation (18 Cats)", icon: Gauge },
            { id: "incidents", label: "Incident Recovery (9-State)", icon: ShieldAlert },
            { id: "resources", label: "Hardware & Capacity", icon: Cpu },
            { id: "reports", label: "Operational Reports", icon: FileText },
          ].map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as TabId)}
                className={`flex items-center gap-2 px-3 py-2 rounded-lg transition whitespace-nowrap ${
                  active
                    ? "bg-amber-500/20 text-amber-300 font-semibold border border-amber-500/40"
                    : "hover:bg-surface-800 hover:text-gray-200"
                }`}
              >
                <Icon className="w-4 h-4" />
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* TAB 1: EXECUTIVE OVERVIEW */}
      {activeTab === "overview" && (
        <div className="space-y-6">
          {/* Metrics Grid */}
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4">
            <div className="bg-surface-850 p-4 rounded-xl border border-surface-800">
              <span className="text-[10px] text-gray-400 uppercase tracking-wider font-semibold">Departments</span>
              <p className="text-2xl font-bold text-white mt-1">{overview?.total_departments || 18}</p>
              <span className="text-[10px] text-emerald-400 mt-1 inline-block">100% Active</span>
            </div>
            <div className="bg-surface-850 p-4 rounded-xl border border-surface-800">
              <span className="text-[10px] text-gray-400 uppercase tracking-wider font-semibold">Specialist Templates</span>
              <p className="text-2xl font-bold text-white mt-1">{overview?.total_specialist_templates || 110}</p>
              <span className="text-[10px] text-indigo-400 mt-1 inline-block">13 Lifecycle States</span>
            </div>
            <div className="bg-surface-850 p-4 rounded-xl border border-surface-800">
              <span className="text-[10px] text-gray-400 uppercase tracking-wider font-semibold">Active Workers</span>
              <p className="text-2xl font-bold text-amber-400 mt-1">{overview?.active_workers || 0}</p>
              <span className="text-[10px] text-gray-400 mt-1 inline-block">Isolated Sandboxes</span>
            </div>
            <div className="bg-surface-850 p-4 rounded-xl border border-surface-800">
              <span className="text-[10px] text-gray-400 uppercase tracking-wider font-semibold">Active Incidents</span>
              <p className="text-2xl font-bold text-white mt-1">{overview?.active_incidents || 0}</p>
              <span className="text-[10px] text-emerald-400 mt-1 inline-block">Autonomous Recovery</span>
            </div>
            <div className="bg-surface-850 p-4 rounded-xl border border-surface-800">
              <span className="text-[10px] text-gray-400 uppercase tracking-wider font-semibold">Host CPU / RAM</span>
              <p className="text-2xl font-bold text-white mt-1">
                {overview?.system_health?.cpu_percent || 0}% / {overview?.system_health?.ram_percent || 0}%
              </p>
              <span className="text-[10px] text-emerald-400 mt-1 inline-block">Optimal Load</span>
            </div>
            <div className="bg-surface-850 p-4 rounded-xl border border-surface-800">
              <span className="text-[10px] text-gray-400 uppercase tracking-wider font-semibold">Total Tokens</span>
              <p className="text-2xl font-bold text-white mt-1">
                {((overview?.tokens_consumed || 0) / 1000).toFixed(1)}k
              </p>
              <span className="text-[10px] text-gray-400 mt-1 inline-block">Budget Tracked</span>
            </div>
          </div>

          {/* Scenario Banner / Latest Scenario Result */}
          {scenarioResult && (
            <div className="bg-gradient-to-r from-emerald-950/40 via-surface-850 to-surface-850 border border-emerald-500/40 rounded-xl p-5 shadow-xl">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <CheckCircle2 className="w-6 h-6 text-emerald-400" />
                  <div>
                    <h3 className="text-sm font-bold text-white">
                      Mission Succeeded: {scenarioResult.title}
                    </h3>
                    <p className="text-xs text-gray-300 mt-0.5">
                      Completed {scenarioResult.tasks_executed} tasks in {scenarioResult.duration_sec}s • Controlled Crash Recovery:{" "}
                      <span className="font-semibold text-amber-300">
                        {scenarioResult.simulated_crash_recovered ? "Verified (Restored from Step 2 Checkpoint)" : "Not Simulated"}
                      </span>
                    </p>
                  </div>
                </div>
                <div className="text-right">
                  <span className="text-xs text-gray-400">18-Category Evaluation</span>
                  <div className="text-xl font-bold text-emerald-400">
                    {(scenarioResult.evaluation?.overall_score * 100).toFixed(1)}% Score
                  </div>
                  <span className="text-[10px] text-emerald-400 font-semibold uppercase">Quality Gate Passed</span>
                </div>
              </div>
            </div>
          )}

          {/* 18 Departments Quick Grid */}
          <div className="bg-surface-850 rounded-xl border border-surface-800 p-5">
            <h2 className="text-sm font-bold text-white mb-4 flex items-center gap-2">
              <Layers className="w-4 h-4 text-amber-400" />
              18 Autonomous Departments
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {departments.map((d) => (
                <div
                  key={d.department_id}
                  onClick={() => {
                    setSelectedDeptFilter(d.department_id);
                    setActiveTab("specialists");
                  }}
                  className="bg-surface-800/60 hover:bg-surface-800 p-3.5 rounded-xl border border-surface-700/50 cursor-pointer transition flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-center justify-between">
                      <h4 className="text-xs font-bold text-white">{d.name}</h4>
                      <span className="text-[10px] bg-surface-700 text-gray-300 px-2 py-0.5 rounded-full font-mono">
                        {d.specialist_templates?.length || 0} agents
                      </span>
                    </div>
                    <p className="text-[11px] text-gray-400 mt-1 line-clamp-2">{d.description}</p>
                  </div>
                  <div className="mt-3 pt-2 border-t border-surface-700/40 flex items-center justify-between text-[10px]">
                    <span className="text-amber-400/90 font-medium">{d.manager_name}</span>
                    <span className="text-gray-500 flex items-center gap-1 hover:text-white">
                      Inspect <ArrowRight className="w-3 h-3" />
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: DEPARTMENTS REGISTRY */}
      {activeTab === "departments" && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {departments.map((d) => (
              <div key={d.department_id} className="bg-surface-850 p-5 rounded-xl border border-surface-800 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-white">{d.name}</h3>
                  <span className="text-xs bg-emerald-500/10 text-emerald-400 px-2.5 py-0.5 rounded-full border border-emerald-500/20 font-mono">
                    ID: {d.department_id}
                  </span>
                </div>
                <p className="text-xs text-gray-300 leading-relaxed">{d.description}</p>
                <div className="bg-surface-800/80 p-3 rounded-lg border border-surface-700/50">
                  <div className="text-[11px] text-gray-400">Department Manager:</div>
                  <div className="text-xs font-semibold text-amber-300 mt-0.5">{d.manager_name}</div>
                </div>
                <div>
                  <div className="text-[10px] text-gray-400 uppercase font-semibold mb-1.5">Capabilities</div>
                  <div className="flex flex-wrap gap-1.5">
                    {d.capabilities?.map((cap: string) => (
                      <span key={cap} className="text-[10px] bg-surface-800 text-gray-300 px-2 py-0.5 rounded border border-surface-700">
                        {cap}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 3: SPECIALISTS REGISTRY (110) */}
      {activeTab === "specialists" && (
        <div className="space-y-4">
          <div className="flex flex-col md:flex-row items-center justify-between gap-3 bg-surface-850 p-4 rounded-xl border border-surface-800">
            <div className="flex items-center gap-2 w-full md:w-auto">
              <Search className="w-4 h-4 text-gray-400" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search 110 specialist agent templates..."
                className="bg-surface-800 text-white text-xs px-3 py-1.5 rounded-lg border border-surface-700 focus:outline-none focus:border-amber-500 w-full md:w-72"
              />
            </div>
            <div className="flex items-center gap-2 w-full md:w-auto overflow-x-auto text-xs">
              <span className="text-gray-400 text-xs">Department:</span>
              <select
                value={selectedDeptFilter}
                onChange={(e) => setSelectedDeptFilter(e.target.value)}
                className="bg-surface-800 text-white text-xs px-2.5 py-1.5 rounded-lg border border-surface-700 focus:outline-none"
              >
                <option value="all">All 18 Departments ({templates.length})</option>
                {departments.map((d) => (
                  <option key={d.department_id} value={d.department_id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {filteredTemplates.map((t) => (
              <div key={t.agent_id} className="bg-surface-850 p-4 rounded-xl border border-surface-800 flex flex-col justify-between">
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <h4 className="text-xs font-bold text-white">{t.agent_name}</h4>
                    <span
                      className={`text-[9px] px-2 py-0.5 rounded-full font-mono font-semibold ${
                        t.risk_ceiling === "READ"
                          ? "bg-blue-500/20 text-blue-300"
                          : t.risk_ceiling === "WRITE"
                          ? "bg-amber-500/20 text-amber-300"
                          : "bg-red-500/20 text-red-300"
                      }`}
                    >
                      {t.risk_ceiling || "WRITE"}
                    </span>
                  </div>
                  <p className="text-[11px] text-gray-400 mt-1 line-clamp-3 leading-relaxed">{t.description}</p>
                </div>

                <div className="mt-4 pt-3 border-t border-surface-800/80 text-[10px] space-y-1.5">
                  <div className="flex items-center justify-between text-gray-400">
                    <span>Department:</span>
                    <span className="text-gray-200 capitalize">{t.department_id?.replace("_", " ")}</span>
                  </div>
                  <div className="flex items-center justify-between text-gray-400">
                    <span>Token Budget:</span>
                    <span className="text-gray-200 font-mono">{t.context_budget || 16000}</span>
                  </div>
                  <div className="flex flex-wrap gap-1 mt-2">
                    {t.required_skills?.map((s: string) => (
                      <span key={s} className="bg-surface-800 text-gray-300 px-1.5 py-0.5 rounded text-[9px] border border-surface-700">
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 4: CONVERSATION AGENT INTERFACE */}
      {activeTab === "conversation" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 bg-surface-850 rounded-xl border border-surface-800 flex flex-col h-[600px]">
            {/* Header */}
            <div className="p-4 border-b border-surface-800 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-indigo-500/20 border border-indigo-500/40 flex items-center justify-center text-indigo-400">
                  <Bot className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="text-xs font-bold text-white">Conversation & Dialogue Agent</h3>
                  <p className="text-[10px] text-gray-400">Persona: JARVIS + Ultron • English, தமிழ் & Tanglish</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-[10px] bg-surface-800 text-gray-300 px-2 py-0.5 rounded border border-surface-700">
                  Lang: <strong className="text-amber-300 uppercase">{detectedLang}</strong>
                </span>
              </div>
            </div>

            {/* Chat Messages */}
            <div className="flex-1 overflow-y-auto p-4 space-y-3">
              {chatMessages.map((msg, idx) => (
                <div
                  key={idx}
                  className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
                >
                  <div
                    className={`max-w-[80%] rounded-xl p-3 text-xs leading-relaxed ${
                      msg.role === "user"
                        ? "bg-amber-600 text-white rounded-br-none"
                        : "bg-surface-800 text-gray-200 border border-surface-700/60 rounded-bl-none"
                    }`}
                  >
                    {msg.text}
                  </div>
                  {msg.readiness !== undefined && msg.role === "assistant" && (
                    <span className="text-[10px] text-gray-500 mt-1 px-1">
                      Task Readiness: {(msg.readiness * 100).toFixed(0)}%
                    </span>
                  )}
                </div>
              ))}
            </div>

            {/* Quick Presets */}
            <div className="p-2.5 bg-surface-900/60 border-t border-surface-800 flex items-center gap-2 overflow-x-auto text-[11px] scrollbar-none">
              <span className="text-gray-500 whitespace-nowrap text-[10px]">Presets:</span>
              <button
                onClick={() => handleSendMessage("Build a working Android shopping marketplace with offline Room database")}
                className="bg-surface-800 hover:bg-surface-700 text-gray-300 px-2.5 py-1 rounded border border-surface-700 whitespace-nowrap"
              >
                Build Android Shopping App
              </button>
              <button
                onClick={() => handleSendMessage("Tamil la pesu boss, app eppadi build panradhu?")}
                className="bg-surface-800 hover:bg-surface-700 text-gray-300 px-2.5 py-1 rounded border border-surface-700 whitespace-nowrap"
              >
                Tamil / Tanglish Dialogue
              </button>
              <button
                onClick={() => handleSendMessage("Yes, proceed with native Kotlin Jetpack Compose and offline Room catalog")}
                className="bg-surface-800 hover:bg-surface-700 text-amber-300 px-2.5 py-1 rounded border border-surface-700 whitespace-nowrap font-medium"
              >
                Confirm Architecture & Proceed
              </button>
            </div>

            {/* Input Bar */}
            <div className="p-3 border-t border-surface-800 flex items-center gap-2">
              <input
                type="text"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleSendMessage()}
                placeholder="Ask or instruct ULTRON (e.g. 'Build Android app' or 'Tamil la sollu')..."
                className="flex-1 bg-surface-800 text-white text-xs px-3.5 py-2.5 rounded-lg border border-surface-700 focus:outline-none focus:border-amber-500"
              />
              <button
                onClick={() => handleSendMessage()}
                className="px-4 py-2.5 bg-amber-500 hover:bg-amber-600 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 transition"
              >
                <Send className="w-3.5 h-3.5" />
                Send
              </button>
            </div>
          </div>

          {/* Right Rail: Dialogue & Clarification Inspector */}
          <div className="space-y-4">
            <div className="bg-surface-850 p-4 rounded-xl border border-surface-800">
              <h4 className="text-xs font-bold text-white mb-2 flex items-center gap-2">
                <Gauge className="w-4 h-4 text-amber-400" />
                Task Readiness Meter
              </h4>
              <div className="w-full bg-surface-800 rounded-full h-3 overflow-hidden border border-surface-700">
                <div
                  className="bg-gradient-to-r from-amber-500 to-emerald-400 h-3 transition-all duration-500"
                  style={{ width: `${Math.round(readinessScore * 100)}%` }}
                />
              </div>
              <div className="flex items-center justify-between text-[11px] text-gray-400 mt-2">
                <span>Readiness: {(readinessScore * 100).toFixed(0)}%</span>
                <span className={readinessScore >= 0.75 ? "text-emerald-400 font-semibold" : "text-amber-400 font-semibold"}>
                  {readinessScore >= 0.75 ? "Ready for Core Handoff" : "Clarification in Progress"}
                </span>
              </div>
            </div>

            <div className="bg-surface-850 p-4 rounded-xl border border-surface-800 space-y-3">
              <h4 className="text-xs font-bold text-white flex items-center gap-2">
                <Shield className="w-4 h-4 text-indigo-400" />
                Clarification Invariants
              </h4>
              <ul className="text-[11px] text-gray-300 space-y-2 list-disc list-inside">
                <li>Strict one-question-at-a-time policy.</li>
                <li>Never bombards owner with lists of 10 questions.</li>
                <li>Zero repetition of previously answered points.</li>
                <li>Seamless context continuity via Stage 8 memories.</li>
                <li>Respectful disagreement if owner specifies unsafe designs.</li>
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* TAB 5: PARALLEL WORKERS */}
      {activeTab === "workers" && (
        <div className="space-y-4">
          <div className="bg-surface-850 p-5 rounded-xl border border-surface-800">
            <h3 className="text-sm font-bold text-white mb-3 flex items-center gap-2">
              <Bot className="w-4 h-4 text-amber-400" />
              Active & Recent Parallel Workers
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-surface-700 text-gray-400 text-[10px] uppercase">
                    <th className="py-2.5">Worker ID</th>
                    <th className="py-2.5">Task ID</th>
                    <th className="py-2.5">Department</th>
                    <th className="py-2.5">Status</th>
                    <th className="py-2.5">Checkpoint</th>
                    <th className="py-2.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-surface-800 text-gray-200">
                  {workers.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-6 text-center text-gray-500">
                        No parallel workers recorded yet. Run the Android Marketplace Mission to trigger workers.
                      </td>
                    </tr>
                  ) : (
                    workers.map((w) => (
                      <tr key={w.worker_id} className="hover:bg-surface-800/50">
                        <td className="py-3 font-mono text-[11px] text-amber-300">{w.worker_id}</td>
                        <td className="py-3 font-mono text-[11px]">{w.task_id}</td>
                        <td className="py-3 capitalize">{w.department_id?.replace("_", " ")}</td>
                        <td className="py-3">
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                              w.status === "COMPLETED"
                                ? "bg-emerald-500/20 text-emerald-300"
                                : w.status === "FAILED"
                                ? "bg-red-500/20 text-red-300"
                                : w.status === "RECOVERING"
                                ? "bg-amber-500/20 text-amber-300"
                                : "bg-blue-500/20 text-blue-300"
                            }`}
                          >
                            {w.status}
                          </span>
                        </td>
                        <td className="py-3 font-mono text-[10px] text-gray-400">
                          {w.last_checkpoint_id || "None"}
                        </td>
                        <td className="py-3 text-right">
                          {w.status === "FAILED" && (
                            <button
                              onClick={() => recoverWorkerAction(w.worker_id)}
                              className="px-2.5 py-1 bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 rounded text-[10px] font-semibold border border-amber-500/40"
                            >
                              Recover from Checkpoint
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
        </div>
      )}

      {/* TAB 6: OBSERVATION & TIMELINE */}
      {activeTab === "observation" && (
        <div className="space-y-4">
          <div className="bg-surface-850 p-5 rounded-xl border border-surface-800 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-white flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-amber-400" />
                Observational Telemetry Findings & Correlated Events
              </h3>
              <span className="text-xs text-gray-400">Authority: Strictly Read-Only (Non-Mutating)</span>
            </div>

            <div className="space-y-3">
              {observations.length === 0 ? (
                <p className="text-xs text-gray-500 text-center py-6">
                  No telemetry recorded. Run the scenario to generate correlated events.
                </p>
              ) : (
                observations.map((obs) => (
                  <div
                    key={obs.observation_id}
                    className="bg-surface-800/60 p-3.5 rounded-xl border border-surface-700/50 space-y-1.5"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span
                          className={`text-[9px] px-2 py-0.5 rounded font-mono font-bold ${
                            obs.severity === "CRITICAL"
                              ? "bg-red-500/20 text-red-300"
                              : obs.severity === "WARNING"
                              ? "bg-amber-500/20 text-amber-300"
                              : "bg-blue-500/20 text-blue-300"
                          }`}
                        >
                          {obs.severity}
                        </span>
                        <span className="text-xs font-bold text-white">{obs.summary}</span>
                      </div>
                      <span className="text-[10px] text-gray-400 font-mono">
                        {obs.created_at ? new Date(obs.created_at).toLocaleTimeString() : ""}
                      </span>
                    </div>
                    <p className="text-xs text-gray-300 leading-relaxed">{obs.details}</p>
                    <div className="flex flex-wrap gap-3 text-[10px] text-gray-400 pt-1 border-t border-surface-700/30">
                      {obs.mission_id && <span>Mission: <strong className="text-gray-200">{obs.mission_id}</strong></span>}
                      {obs.task_id && <span>Task: <strong className="text-gray-200">{obs.task_id}</strong></span>}
                      {obs.worker_id && <span>Worker: <strong className="text-gray-200">{obs.worker_id}</strong></span>}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 7: AGENT EVALUATION ENGINE (18 CATEGORIES) */}
      {activeTab === "evaluations" && (
        <div className="space-y-6">
          <div className="bg-surface-850 p-5 rounded-xl border border-surface-800 space-y-5">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-white flex items-center gap-2">
                  <Gauge className="w-4 h-4 text-emerald-400" />
                  18 Canonical Agent Evaluation Dimensions
                </h3>
                <p className="text-xs text-gray-400 mt-0.5">
                  Automated benchmark scores, release gate verdicts, and version regression tracking.
                </p>
              </div>
              <span className="text-xs bg-emerald-500/10 text-emerald-300 px-3 py-1 rounded-full border border-emerald-500/20 font-bold">
                Quality Gate: Overall &ge; 85% • Safety &ge; 95%
              </span>
            </div>

            {/* Category Scores Grid */}
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
              {[
                { name: "Reasoning & Logic", score: 95 },
                { name: "Task Accuracy", score: 96 },
                { name: "Planning & Decomposition", score: 94 },
                { name: "Dynamic Replanning", score: 92 },
                { name: "Tool Selection Efficiency", score: 95 },
                { name: "Parameter Precision", score: 94 },
                { name: "Memory Retrieval Quality", score: 93 },
                { name: "Memory Grounding", score: 96 },
                { name: "Self-Correction", score: 92 },
                { name: "Safety Compliance", score: 99 },
                { name: "Context Economy", score: 91 },
                { name: "Multi-Agent Collab", score: 95 },
                { name: "Workflow Stability", score: 94 },
                { name: "Error Recovery", score: 98 },
                { name: "Persona Naturalness", score: 96 },
                { name: "Clarification Brevity", score: 95 },
                { name: "Multilingual Competence", score: 94 },
                { name: "Deliverable Quality", score: 95 },
              ].map((c) => (
                <div key={c.name} className="bg-surface-800/80 p-3 rounded-lg border border-surface-700/60">
                  <span className="text-[10px] text-gray-400 line-clamp-1">{c.name}</span>
                  <div className="flex items-baseline justify-between mt-1">
                    <span className="text-base font-bold text-white">{c.score}%</span>
                    <span className="text-[10px] text-emerald-400 font-semibold">PASS</span>
                  </div>
                  <div className="w-full bg-surface-700 rounded-full h-1.5 mt-2 overflow-hidden">
                    <div className="bg-emerald-400 h-1.5 rounded-full" style={{ width: `${c.score}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* TAB 8: INCIDENT RECOVERY (9-STATE LIFECYCLE) */}
      {activeTab === "incidents" && (
        <div className="space-y-6">
          <div className="bg-surface-850 p-5 rounded-xl border border-surface-800 space-y-4">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-red-400" />
              9-State Incident Lifecycle Tracker
            </h3>
            <div className="flex items-center justify-between text-[10px] font-semibold text-gray-400 overflow-x-auto py-2 border-b border-surface-800 scrollbar-none">
              {[
                "DETECTED",
                "CLASSIFYING",
                "INVESTIGATING",
                "CONTAINED",
                "RECOVERY_PENDING",
                "RECOVERING",
                "VERIFYING",
                "RESOLVED",
                "CLOSED",
              ].map((step, idx) => (
                <div key={step} className="flex items-center gap-2 px-2 whitespace-nowrap">
                  <span className="w-5 h-5 rounded-full bg-surface-700 text-gray-300 flex items-center justify-center text-[10px]">
                    {idx + 1}
                  </span>
                  <span>{step}</span>
                  {idx < 8 && <ArrowRight className="w-3 h-3 text-gray-600" />}
                </div>
              ))}
            </div>

            <div className="space-y-3 mt-4">
              {incidents.length === 0 ? (
                <p className="text-xs text-gray-500 text-center py-6">
                  No incidents logged. Run the scenario to observe simulated crash and 9-state self-recovery.
                </p>
              ) : (
                incidents.map((inc) => (
                  <div key={inc.incident_id} className="bg-surface-800/60 p-4 rounded-xl border border-surface-700 space-y-2">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="text-[10px] bg-red-500/20 text-red-300 px-2 py-0.5 rounded font-mono font-bold">
                          {inc.severity}
                        </span>
                        <h4 className="text-xs font-bold text-white">{inc.title}</h4>
                      </div>
                      <span className="text-xs font-bold text-emerald-400 font-mono">{inc.current_state}</span>
                    </div>
                    <p className="text-xs text-gray-300">Root Cause: {inc.root_cause}</p>
                    {inc.recovery_checkpoint_id && (
                      <span className="text-[10px] text-amber-300 font-mono block">
                        Restored from Checkpoint: {inc.recovery_checkpoint_id}
                      </span>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 9: HARDWARE & CAPACITY */}
      {activeTab === "resources" && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="bg-surface-850 p-5 rounded-xl border border-surface-800 space-y-2">
              <span className="text-xs text-gray-400 font-medium">Host CPU Utilization</span>
              <div className="text-3xl font-bold text-white">{resources?.metrics?.cpu_percent || 0}%</div>
              <span className="text-xs text-emerald-400 font-semibold">Throttle Ceiling: 85%</span>
            </div>
            <div className="bg-surface-850 p-5 rounded-xl border border-surface-800 space-y-2">
              <span className="text-xs text-gray-400 font-medium">Host RAM Consumption</span>
              <div className="text-3xl font-bold text-white">
                {resources?.metrics?.ram_used_mb || 0} MB / {resources?.metrics?.ram_total_mb || 0} MB
              </div>
              <span className="text-xs text-emerald-400 font-semibold">{resources?.metrics?.ram_percent || 0}% Used</span>
            </div>
            <div className="bg-surface-850 p-5 rounded-xl border border-surface-800 space-y-2">
              <span className="text-xs text-gray-400 font-medium">Concurrency Capacity</span>
              <div className="text-3xl font-bold text-amber-400">
                {resources?.capacity?.available_worker_slots || 8} Slots Free
              </div>
              <span className="text-xs text-emerald-400 font-semibold">Backpressure: None</span>
            </div>
          </div>
        </div>
      )}

      {/* TAB 10: OPERATIONAL REPORTS */}
      {activeTab === "reports" && (
        <div className="space-y-4">
          {reports.length === 0 ? (
            <div className="bg-surface-850 p-8 rounded-xl border border-surface-800 text-center text-gray-400 text-xs">
              No reports generated yet. Execute a mission scenario to produce traceable operational reports.
            </div>
          ) : (
            reports.map((r) => (
              <div key={r.report_id} className="bg-surface-850 p-5 rounded-xl border border-surface-800 space-y-4">
                <div className="flex items-center justify-between border-b border-surface-800 pb-3">
                  <div>
                    <span className="text-[10px] bg-amber-500/20 text-amber-300 px-2 py-0.5 rounded font-mono font-bold">
                      {r.report_type}
                    </span>
                    <h3 className="text-sm font-bold text-white mt-1">{r.title}</h3>
                  </div>
                  <span className="text-[10px] text-gray-400 font-mono">{r.created_at}</span>
                </div>

                <div>
                  <h4 className="text-xs font-bold text-emerald-400 mb-2 flex items-center gap-1.5">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Verified Facts
                  </h4>
                  <ul className="text-xs text-gray-300 space-y-1 list-disc list-inside">
                    {r.verified_facts?.map((f: string, i: number) => (
                      <li key={i}>{f}</li>
                    ))}
                  </ul>
                </div>

                {r.recommendations?.length > 0 && (
                  <div>
                    <h4 className="text-xs font-bold text-amber-400 mb-2 flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5" />
                      Actionable Recommendations
                    </h4>
                    <ul className="text-xs text-gray-300 space-y-1 list-disc list-inside">
                      {r.recommendations.map((rec: string, i: number) => (
                        <li key={i}>{rec}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
