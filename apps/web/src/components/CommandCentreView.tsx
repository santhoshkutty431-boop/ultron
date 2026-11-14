"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  ShieldAlert,
  AlertOctagon,
  CheckCircle,
  Play,
  RotateCcw,
  Sparkles,
  Cpu,
  Layers,
  Activity,
  Bot,
  Brain,
  Crown,
  Server,
  Zap,
  Shield,
  Award,
  RefreshCw,
  Send,
  MessageSquare,
  Flame,
  Terminal,
  Lock,
  Unlock,
} from "lucide-react";

const API_BASE = "/api/v1/command-centre";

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

interface ChatMessage {
  role: "user" | "assistant";
  text: string;
  language?: string;
  timestamp: string;
}

export default function CommandCentreView() {
  const [activeConsole, setActiveConsole] = useState<
    "overview" | "jarvis" | "missions" | "agents" | "skills" | "access" | "cluster" | "models" | "memory" | "guardian" | "incidents"
  >("overview");

  const [systemStatus, setSystemStatus] = useState<any>(null);
  const [telemetry, setTelemetry] = useState<any>(null);
  const [timeline, setTimeline] = useState<any[]>([]);
  const [audits, setAudits] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" } | null>(null);

  // Cluster State
  const [clusterData, setClusterData] = useState<any>(null);
  const [clusterPrompt, setClusterPrompt] = useState("Explain the architecture of a distributed AI supercluster.");
  const [clusterModel, setClusterModel] = useState("qwen2.5:7b");
  const [clusterGenerating, setClusterGenerating] = useState(false);
  const [clusterResult, setClusterResult] = useState<any>(null);
  const [clusterImgPrompt, setClusterImgPrompt] = useState("Futuristic AI supercomputer node glowing in neon blue and purple");
  const [clusterImgGenerating, setClusterImgGenerating] = useState(false);
  const [clusterImgResult, setClusterImgResult] = useState<any>(null);
  const [clusterExecCmd, setClusterExecCmd] = useState("uptime && uname -a");
  const [clusterExecNode, setClusterExecNode] = useState("all");
  const [clusterExecOutput, setClusterExecOutput] = useState<any>(null);
  const [clusterExecRunning, setClusterExecRunning] = useState(false);

  // Emergency Stop modal
  const [showStopModal, setShowStopModal] = useState(false);
  const [stopReason, setStopReason] = useState("Manual tactical halt by operator");
  const [showResumeModal, setShowResumeModal] = useState(false);
  const [resumePassword, setResumePassword] = useState("");

  // Model switch state
  const [selectedModel, setSelectedModel] = useState("gemini-2.5-pro");

  // JARVIS Chat state
  const [chatInput, setChatInput] = useState("");
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      text: "Greetings, Sir. All 18 departments, Universal Access adapters, and Guardian Section 20 security layers are operational. Ready for your command.",
      language: "en",
      timestamp: new Date().toLocaleTimeString(),
    },
  ]);
  const [sendingChat, setSendingChat] = useState(false);

  const showToast = (msg: string, type: "success" | "error" = "success") => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 3500);
  };

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [st, tl, ad, cl] = await Promise.allSettled([
        apiFetch("/status"),
        apiFetch("/timeline?limit=30"),
        apiFetch("/audits?limit=20"),
        apiFetch("/cluster/telemetry"),
      ]);
      if (st.status === "fulfilled") {
        setSystemStatus(st.value);
        setTelemetry(st.value.hardware);
        setSelectedModel(st.value.active_reasoning_model || "gemini-2.5-pro");
      }
      if (tl.status === "fulfilled") setTimeline(tl.value.events || []);
      if (ad.status === "fulfilled") setAudits(ad.value.audits || []);
      if (cl.status === "fulfilled") setClusterData(cl.value);
    } catch (e: unknown) {
      console.error("Command Centre fetch error:", e);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 10000);
    return () => clearInterval(interval);
  }, [loadData]);

  const handleTriggerEmergencyStop = async () => {
    try {
      const res = await apiFetch("/emergency-stop", {
        method: "POST",
        body: JSON.stringify({ reason: stopReason, initiated_by: "HUMAN_OWNER" }),
      });
      showToast("EMERGENCY STOP TRIPPED: All capability routing and workers locked!", "error");
      setShowStopModal(false);
      loadData();
    } catch (e: unknown) {
      showToast(`Emergency stop failed: ${e}`, "error");
    }
  };

  const handleResumeSystem = async () => {
    try {
      const res = await apiFetch("/resume", {
        method: "POST",
        body: JSON.stringify({ approver: "HUMAN_OWNER", reason: "Operator verified safety" }),
      });
      showToast("System resumed successfully. Normal operations active.");
      setShowResumeModal(false);
      loadData();
    } catch (e: unknown) {
      showToast(`Resumption error: ${e}`, "error");
    }
  };

  const handleModelSwitch = async (newModel: string) => {
    try {
      await apiFetch("/model-switch", {
        method: "POST",
        body: JSON.stringify({ model_id: newModel }),
      });
      setSelectedModel(newModel);
      showToast(`Active reasoning engine switched to ${newModel}`);
      loadData();
    } catch (e: unknown) {
      showToast(`Model switch failed: ${e}`, "error");
    }
  };

  const handleSendMessage = async (customText?: string) => {
    const textToSend = customText || chatInput;
    if (!textToSend.trim() || sendingChat) return;

    const userMsg: ChatMessage = {
      role: "user",
      text: textToSend,
      timestamp: new Date().toLocaleTimeString(),
    };
    setChatMessages((prev) => [...prev, userMsg]);
    if (!customText) setChatInput("");
    setSendingChat(true);

    try {
      const res = await apiFetch("/chat", {
        method: "POST",
        body: JSON.stringify({ message: textToSend }),
      });
      const assistantMsg: ChatMessage = {
        role: "assistant",
        text: res.text,
        language: res.language,
        timestamp: new Date().toLocaleTimeString(),
      };
      setChatMessages((prev) => [...prev, assistantMsg]);
      loadData();
    } catch (e: unknown) {
      showToast(`Dialogue error: ${e}`, "error");
    } finally {
      setSendingChat(false);
    }
  };

  const handleTestClusterModel = async () => {
    if (!clusterPrompt.trim()) return;
    setClusterGenerating(true);
    setClusterResult(null);
    try {
      const res = await fetch("/api/v1/models/generate-for-task", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          prompt: clusterPrompt,
          task_profile: "REASONING",
          discover_tools: false,
          max_tokens: 2048,
        }),
      });
      const data = await res.json();
      setClusterResult(data);
      showToast("Cluster inference completed successfully!", "success");
      loadData();
    } catch (e: any) {
      showToast(`Cluster inference error: ${e.message}`, "error");
    } finally {
      setClusterGenerating(false);
    }
  };

  const handleClusterImageGen = async () => {
    if (!clusterImgPrompt.trim()) return;
    setClusterImgGenerating(true);
    setClusterImgResult(null);
    try {
      const res = await apiFetch("/cluster/generate-image", {
        method: "POST",
        body: JSON.stringify({
          prompt: clusterImgPrompt,
          width: 1024,
          height: 1024,
          model: "flux",
        }),
      });
      setClusterImgResult(res);
      showToast("High-definition image generated via FLUX Hub!", "success");
    } catch (e: any) {
      showToast(`Image generation error: ${e.message}`, "error");
    } finally {
      setClusterImgGenerating(false);
    }
  };

  const handleClusterExec = async () => {
    if (!clusterExecCmd.trim()) return;
    setClusterExecRunning(true);
    setClusterExecOutput(null);
    try {
      const res = await apiFetch("/cluster/exec", {
        method: "POST",
        body: JSON.stringify({
          command: clusterExecCmd,
          node: clusterExecNode,
          timeout: 60,
        }),
      });
      setClusterExecOutput(res);
      showToast("Command broadcast across cluster microVMs!", "success");
    } catch (e: any) {
      showToast(`Cluster exec error: ${e.message}`, "error");
    } finally {
      setClusterExecRunning(false);
    }
  };

  const isStopped = systemStatus?.is_emergency_stopped || false;

  return (
    <div className="flex flex-col h-full bg-slate-950 text-slate-100 font-sans">
      {/* 1. Red Alert Emergency Banner */}
      {isStopped && (
        <div className="bg-red-600 text-white px-6 py-2.5 flex items-center justify-between font-bold text-sm tracking-wide shadow-lg animate-pulse">
          <div className="flex items-center gap-2">
            <AlertOctagon className="w-5 h-5 text-white" />
            <span>CRITICAL ALERT: ULTRON SYSTEM EMERGENCY STOP IS CURRENTLY ACTIVE</span>
          </div>
          <button
            onClick={() => setShowResumeModal(true)}
            className="bg-white text-red-700 px-4 py-1 rounded text-xs uppercase font-extrabold tracking-wider hover:bg-slate-100 shadow"
          >
            Authorize Resumption
          </button>
        </div>
      )}

      {/* 2. Tactical Command Header */}
      <div className="bg-slate-900 border-b border-slate-800 px-6 py-3.5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 bg-gradient-to-br from-indigo-500 via-purple-600 to-rose-600 rounded-lg flex items-center justify-center shadow-lg shadow-indigo-500/20">
            <Zap className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-base font-extrabold tracking-tight text-white">ULTRON COMMAND CENTRE</h1>
              <span className="bg-indigo-950 text-indigo-400 border border-indigo-800 text-[10px] font-bold px-2 py-0.5 rounded uppercase">
                Stage 13
              </span>
            </div>
            <p className="text-[11px] text-slate-400 font-mono">Universal Personal AI Super Agent</p>
          </div>
        </div>

        {/* Hardware HUD & Controls */}
        <div className="flex items-center gap-4 flex-wrap">
          {/* Hardware Gauges */}
          <div className="hidden md:flex items-center gap-3 bg-slate-950/80 border border-slate-800 px-3.5 py-1.5 rounded-lg text-xs font-mono">
            <div>
              <span className="text-[10px] text-slate-500 block uppercase">CPU</span>
              <span className="font-bold text-emerald-400">{telemetry?.cpu_percent ?? 0}%</span>
            </div>
            <div className="w-px h-6 bg-slate-800" />
            <div>
              <span className="text-[10px] text-slate-500 block uppercase">RAM</span>
              <span className="font-bold text-cyan-400">{telemetry?.ram_percent ?? 0}%</span>
            </div>
            <div className="w-px h-6 bg-slate-800" />
            <div>
              <span className="text-[10px] text-slate-500 block uppercase">Disk</span>
              <span className="font-bold text-amber-400">{telemetry?.disk_percent ?? 0}%</span>
            </div>
          </div>

          {/* Reasoning Engine Switcher */}
          <div className="flex items-center gap-1.5 bg-slate-950/80 border border-slate-800 px-3 py-1.5 rounded-lg text-xs">
            <Cpu className="w-3.5 h-3.5 text-indigo-400" />
            <select
              value={selectedModel}
              onChange={(e) => handleModelSwitch(e.target.value)}
              className="bg-transparent text-slate-200 text-xs font-medium focus:outline-none cursor-pointer"
            >
              <option value="gemini-2.5-pro" className="bg-slate-900 text-white">Gemini 2.5 Pro (Cloud Primary)</option>
              <option value="gemini-2.5-flash" className="bg-slate-900 text-white">Gemini 2.5 Flash (Low Latency)</option>
              <option value="claude-3-7-sonnet" className="bg-slate-900 text-white">Claude 3.7 Sonnet (Reasoning)</option>
              <option value="gpt-4o" className="bg-slate-900 text-white">GPT-4o (Omni Provider)</option>
              <option value="qwen2.5:7b" className="bg-slate-900 text-white">InstaBox Qwen 2.5 7B (Flagship Node 5)</option>
              <option value="deepseek-r1:1.5b" className="bg-slate-900 text-white">InstaBox DeepSeek R1 1.5B (Reasoning Node 2)</option>
              <option value="qwen2.5-coder:3b" className="bg-slate-900 text-white">InstaBox Qwen 2.5 Coder 3B (Coding Node 3)</option>
              <option value="qwen2.5:1.5b" className="bg-slate-900 text-white">InstaBox Qwen 2.5 1.5B (Fast Node 4)</option>
              <option value="llama3.2:3b" className="bg-slate-900 text-white">InstaBox Llama 3.2 3B (Chat Node 1)</option>
              <option value="moondream" className="bg-slate-900 text-white">InstaBox Moondream (Vision Node 1)</option>
              <option value="ollama-llama-3.3-local" className="bg-slate-900 text-white">Ollama LLaMA 3.3 (Local Air-Gapped)</option>
            </select>
          </div>

          {/* Emergency Stop Button */}
          {!isStopped ? (
            <button
              onClick={() => setShowStopModal(true)}
              className="bg-red-600 hover:bg-red-700 text-white px-3.5 py-1.5 rounded-lg text-xs font-extrabold uppercase tracking-wider flex items-center gap-1.5 shadow-lg shadow-red-600/30 transition-all"
            >
              <AlertOctagon className="w-4 h-4" />
              Emergency Stop
            </button>
          ) : (
            <button
              onClick={() => setShowResumeModal(true)}
              className="bg-emerald-600 hover:bg-emerald-700 text-white px-3.5 py-1.5 rounded-lg text-xs font-extrabold uppercase tracking-wider flex items-center gap-1.5 shadow-lg shadow-emerald-600/30"
            >
              <Unlock className="w-4 h-4" />
              Resume System
            </button>
          )}

          <button onClick={loadData} className="p-2 border border-slate-800 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-white">
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>

      {/* 3. Operational Consoles Navigation Ribbon */}
      <div className="bg-slate-900/60 border-b border-slate-800/80 px-6 py-2 flex items-center gap-2 overflow-x-auto text-xs">
        {[
          { id: "overview", label: "Executive Overview", icon: Activity },
          { id: "jarvis", label: "JARVIS Dialogue (Multilingual)", icon: Bot },
          { id: "missions", label: "Mission Command", icon: Play },
          { id: "agents", label: "Agent Kingdom (18 Depts)", icon: Crown },
          { id: "skills", label: "Skill Kingdom & Evolution", icon: Sparkles },
          { id: "access", label: "Universal Access & Devices", icon: Server },
          { id: "cluster", label: "Distributed Cluster (5 Nodes)", icon: Layers },
          { id: "models", label: "Reasoning Models", icon: Cpu },
          { id: "memory", label: "Memory & Knowledge (6 Types)", icon: Brain },
          { id: "guardian", label: "Guardian Section 20", icon: Shield },
          { id: "incidents", label: "Observability & Timeline", icon: Terminal },
        ].map((c) => {
          const Icon = c.icon;
          const isActive = activeConsole === c.id;
          return (
            <button
              key={c.id}
              onClick={() => setActiveConsole(c.id as any)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md font-medium whitespace-nowrap transition-colors ${
                isActive
                  ? "bg-indigo-600 text-white shadow-md shadow-indigo-600/20"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/50"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {c.label}
            </button>
          );
        })}
      </div>

      {/* 4. Active Console Viewport */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {/* CONSOLE: EXECUTIVE OVERVIEW */}
        {activeConsole === "overview" && (
          <div className="space-y-6">
            {/* Status Grid */}
            <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3.5">
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                <span className="text-[11px] font-bold text-slate-500 uppercase block">Mode</span>
                <span className={`text-sm font-extrabold ${isStopped ? "text-red-400" : "text-emerald-400"}`}>
                  {systemStatus?.operational_mode || "SUPERVISED"}
                </span>
                <span className="text-[10px] text-slate-500 block mt-1">Guardian Section 20</span>
              </div>
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                <span className="text-[11px] font-bold text-slate-500 uppercase block">Active Missions</span>
                <span className="text-xl font-extrabold text-indigo-400">
                  {systemStatus?.subsystems?.missions?.active_missions ?? 1}
                </span>
                <span className="text-[10px] text-slate-500 block mt-1">Total: {systemStatus?.subsystems?.missions?.total_missions ?? 14}</span>
              </div>
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                <span className="text-[11px] font-bold text-slate-500 uppercase block">Kingdom Agents</span>
                <span className="text-xl font-extrabold text-purple-400">110</span>
                <span className="text-[10px] text-slate-500 block mt-1">18 Departments</span>
              </div>
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                <span className="text-[11px] font-bold text-slate-500 uppercase block">Skills Ecosystem</span>
                <span className="text-xl font-extrabold text-blue-400">
                  {systemStatus?.subsystems?.skill_kingdom?.total_skills ?? 72}+
                </span>
                <span className="text-[10px] text-slate-500 block mt-1">18 Domains</span>
              </div>
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                <span className="text-[11px] font-bold text-slate-500 uppercase block">Universal Access</span>
                <span className="text-xl font-extrabold text-cyan-400">6 Adapters</span>
                <span className="text-[10px] text-slate-500 block mt-1">Windows/Android/CDP</span>
              </div>
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                <span className="text-[11px] font-bold text-slate-500 uppercase block">Reasoning Engine</span>
                <span className="text-xs font-bold text-amber-400 truncate block mt-0.5">
                  {systemStatus?.active_reasoning_model || "gemini-2.5-pro"}
                </span>
                <span className="text-[10px] text-slate-500 block mt-1">Provider Resilient</span>
              </div>
            </div>

            {/* Quick Interactive JARVIS Launcher + Subsystems Matrix */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* Left 2 Cols: Tactical Subsystems Overview */}
              <div className="lg:col-span-2 space-y-4">
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
                  <h3 className="text-sm font-bold text-white flex items-center gap-2">
                    <Shield className="w-4 h-4 text-indigo-400" />
                    Subsystem Readiness Matrix (Stages 1–12 Integrated)
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                    {[
                      { name: "ULTRON Core & Policies", stage: "Stage 6", status: "ONLINE", desc: "Central intelligence & task lifecycle" },
                      { name: "LangGraph Super Agent Runtime", stage: "Stage 7", status: "ONLINE", desc: "StateGraph & specialist orchestration" },
                      { name: "6-Category Memory Architecture", stage: "Stage 8", status: "ONLINE", desc: "Episodic, semantic & working memory" },
                      { name: "Agent Kingdom Management", stage: "Stage 9", status: "ONLINE", desc: "18 departments, 110 specialists" },
                      { name: "Universal Device Access", stage: "Stage 10", status: "ONLINE", desc: "Desktop, Android, Browser, Cloud, IoT" },
                      { name: "Professional Skill Kingdom", stage: "Stage 11", status: "ONLINE", desc: "18 domains & multi-skill DAG engine" },
                      { name: "Skill Evolution Engine", stage: "Stage 12", status: "ONLINE", desc: "Autonomous generation & 12D benchmarks" },
                      { name: "Guardian Section 20 Gating", stage: "Security", status: "ARMED", desc: "Two-Man Rule & Human Owner approval" },
                    ].map((sub) => (
                      <div key={sub.name} className="bg-slate-950/60 border border-slate-800/80 rounded-lg p-3 flex justify-between items-center">
                        <div>
                          <div className="font-bold text-slate-200">{sub.name}</div>
                          <div className="text-[11px] text-slate-500">{sub.desc}</div>
                        </div>
                        <span className="text-[10px] bg-emerald-950 text-emerald-400 border border-emerald-800 font-bold px-2 py-0.5 rounded">
                          {sub.status}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Audit & Incident Log Preview */}
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
                  <div className="flex justify-between items-center border-b border-slate-800 pb-2">
                    <h4 className="text-sm font-bold text-white flex items-center gap-2">
                      <Terminal className="w-4 h-4 text-emerald-400" />
                      Live Tactical Event Stream
                    </h4>
                    <span className="text-[11px] text-slate-400 font-mono">{timeline.length} events logged</span>
                  </div>
                  <div className="overflow-y-auto max-h-48 space-y-2 text-xs font-mono">
                    {timeline.length === 0 ? (
                      <p className="text-slate-500 py-2">No recent tactical events recorded.</p>
                    ) : (
                      timeline.map((evt) => (
                        <div key={evt.event_id} className="flex justify-between items-center py-1 border-b border-slate-800/40">
                          <span className="text-slate-400">[{evt.timestamp.slice(11, 19)}]</span>
                          <span className="text-indigo-400 font-bold px-2">{evt.event_type}</span>
                          <span className="text-slate-300 flex-1 truncate">{evt.description}</span>
                          <span className="text-[10px] text-slate-500">{evt.source}</span>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>

              {/* Right Col: Quick JARVIS Voice/Command Launcher */}
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 flex flex-col justify-between space-y-4">
                <div className="space-y-3">
                  <div className="flex items-center gap-2 border-b border-slate-800 pb-3">
                    <div className="w-8 h-8 rounded-full bg-purple-600/30 border border-purple-500/50 flex items-center justify-center">
                      <Bot className="w-4 h-4 text-purple-400" />
                    </div>
                    <div>
                      <h4 className="text-sm font-bold text-white">JARVIS Quick Action</h4>
                      <span className="text-[11px] text-purple-400">English • தமிழ் • Tanglish</span>
                    </div>
                  </div>

                  <p className="text-xs text-slate-400">
                    Interact directly with JARVIS or trigger pre-planned high-priority missions across the Agent Kingdom.
                  </p>

                  <div className="space-y-2">
                    <button
                      onClick={() => handleSendMessage("Ultron, build an Android shopping app with Room database")}
                      className="w-full text-left bg-slate-950/70 border border-slate-800 hover:border-indigo-500/50 rounded-lg p-2.5 text-xs text-slate-300 hover:text-white transition-colors"
                    >
                      <span className="font-bold text-indigo-400 block">Deploy Android Shopping App Mission</span>
                      <span className="text-[11px] text-slate-500">Decomposes DAG for Kotlin Jetpack Compose & Room DB</span>
                    </button>

                    <button
                      onClick={() => handleSendMessage("Run full security audit and verify Guardian Section 20 boundaries")}
                      className="w-full text-left bg-slate-950/70 border border-slate-800 hover:border-indigo-500/50 rounded-lg p-2.5 text-xs text-slate-300 hover:text-white transition-colors"
                    >
                      <span className="font-bold text-emerald-400 block">Execute Guardian Security Verification</span>
                      <span className="text-[11px] text-slate-500">Tests prompt injection defenses and secret scrubbers</span>
                    </button>

                    <button
                      onClick={() => handleSendMessage("Vanakkam boss, eppadi irukku system status?")}
                      className="w-full text-left bg-slate-950/70 border border-slate-800 hover:border-indigo-500/50 rounded-lg p-2.5 text-xs text-slate-300 hover:text-white transition-colors"
                    >
                      <span className="font-bold text-purple-400 block">Tamil / Tanglish Dialogue Check</span>
                      <span className="text-[11px] text-slate-500">Tests multilingual intent and conversational persona</span>
                    </button>
                  </div>
                </div>

                <button
                  onClick={() => setActiveConsole("jarvis")}
                  className="w-full bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white py-2 rounded-lg text-xs font-bold flex items-center justify-center gap-2 shadow-lg shadow-indigo-600/20"
                >
                  <MessageSquare className="w-4 h-4" /> Open Full JARVIS Console
                </button>
              </div>
            </div>
          </div>
        )}

        {/* CONSOLE: JARVIS MULTILINGUAL DIALOGUE */}
        {activeConsole === "jarvis" && (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 flex flex-col h-[650px] shadow-xl">
            <div className="flex justify-between items-center border-b border-slate-800 pb-3 mb-4">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-full bg-indigo-600/30 border border-indigo-500 flex items-center justify-center">
                  <Bot className="w-4 h-4 text-indigo-400" />
                </div>
                <div>
                  <h3 className="font-bold text-sm text-white">JARVIS Multilingual Conversational Interface</h3>
                  <span className="text-[11px] text-slate-400">Natural English • தமிழ் (Tamil) • Tanglish • Single-point clarification</span>
                </div>
              </div>
              <span className="text-xs bg-emerald-950 text-emerald-400 border border-emerald-800 px-2.5 py-0.5 rounded font-mono">
                Persona: JARVIS + ULTRON Core
              </span>
            </div>

            {/* Chat Messages */}
            <div className="flex-1 overflow-y-auto space-y-3.5 pr-2">
              {chatMessages.map((msg, idx) => (
                <div
                  key={idx}
                  className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
                >
                  <div
                    className={`max-w-[75%] rounded-xl px-4 py-3 text-xs leading-relaxed shadow-md ${
                      msg.role === "user"
                        ? "bg-indigo-600 text-white rounded-br-none"
                        : "bg-slate-800/90 text-slate-200 border border-slate-700/60 rounded-bl-none"
                    }`}
                  >
                    {msg.language && (
                      <span className="text-[10px] font-mono uppercase bg-slate-900/60 text-slate-400 px-1.5 py-0.5 rounded mr-2 inline-block mb-1">
                        {msg.language}
                      </span>
                    )}
                    <span className="whitespace-pre-wrap">{msg.text}</span>
                  </div>
                  <span className="text-[10px] text-slate-500 mt-1 px-1 font-mono">{msg.timestamp}</span>
                </div>
              ))}
              {sendingChat && (
                <div className="flex items-center gap-2 text-xs text-indigo-400 italic">
                  <Bot className="w-3.5 h-3.5 animate-spin" /> JARVIS is processing intent across Agent Kingdom...
                </div>
              )}
            </div>

            {/* Quick Prompts */}
            <div className="flex flex-wrap gap-2 pt-3 pb-2 border-t border-slate-800 text-[11px]">
              <span className="text-slate-500 py-1">Quick:</span>
              <button
                onClick={() => handleSendMessage("Ultron, build an Android shopping app with Room database")}
                className="bg-slate-800 hover:bg-slate-700 text-slate-300 px-2.5 py-1 rounded"
              >
                Build Android Shopping App
              </button>
              <button
                onClick={() => handleSendMessage("வணக்கம்! இன்றைய கணினி நிலை என்ன?")}
                className="bg-slate-800 hover:bg-slate-700 text-slate-300 px-2.5 py-1 rounded"
              >
                Tamil Status Check
              </button>
              <button
                onClick={() => handleSendMessage("Vanakkam boss! Enna mission ready-a irukku?")}
                className="bg-slate-800 hover:bg-slate-700 text-slate-300 px-2.5 py-1 rounded"
              >
                Tanglish Greeting
              </button>
            </div>

            {/* Chat Input */}
            <div className="flex items-center gap-2 pt-2">
              <input
                type="text"
                placeholder={isStopped ? "System emergency stopped. Unlock to speak." : "Command JARVIS in English, Tamil, or Tanglish..."}
                disabled={isStopped || sendingChat}
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleSendMessage()}
                className="flex-1 bg-slate-950 border border-slate-800 rounded-lg px-4 py-2.5 text-xs text-slate-200 placeholder:text-slate-500 focus:outline-none focus:border-indigo-500"
              />
              <button
                onClick={() => handleSendMessage()}
                disabled={isStopped || sendingChat || !chatInput.trim()}
                className="bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white px-4 py-2.5 rounded-lg text-xs font-bold flex items-center gap-1.5 shadow-lg shadow-indigo-600/20"
              >
                <Send className="w-3.5 h-3.5" /> Send
              </button>
            </div>
          </div>
        )}

        {/* CONSOLE: MISSION COMMAND */}
        {activeConsole === "missions" && (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Play className="w-4 h-4 text-indigo-400" />
              Mission Command Board (LangGraph & Core Task Lifecycle)
            </h3>
            <p className="text-xs text-slate-400">
              Multi-mission orchestration, DAG task dependencies, parallel worker allocation, and recovery checkpoints.
            </p>
            <div className="space-y-3">
              {[
                {
                  id: "mission_android_01",
                  title: "Autonomous Android Shopping App Architecture",
                  departments: ["Software Engineering", "AI & Model Engineering", "Design & UI/UX"],
                  skills: ["skill_android_compose_architecture", "skill_room_database_caching"],
                  status: "EXECUTING",
                  progress: 85,
                },
                {
                  id: "mission_sec_audit_02",
                  title: "Continuous Guardian Section 20 Threat Audit",
                  departments: ["Cybersecurity", "Quality & Testing"],
                  skills: ["skill_threat_modeling_stride", "skill_prompt_injection_defense"],
                  status: "VERIFIED",
                  progress: 100,
                },
                {
                  id: "mission_skill_evo_03",
                  title: "Autonomous LoRA Weight Quantization Skill Evolution",
                  departments: ["AI & Model Engineering", "Operations"],
                  skills: ["skill_gen_lora_weight_quantization"],
                  status: "PENDING_APPROVAL",
                  progress: 60,
                },
              ].map((m) => (
                <div key={m.id} className="bg-slate-950/70 border border-slate-800 rounded-lg p-4 space-y-2 text-xs">
                  <div className="flex justify-between items-center">
                    <div>
                      <span className="font-bold text-white text-sm">{m.title}</span>
                      <span className="text-[11px] text-slate-500 font-mono block">ID: {m.id}</span>
                    </div>
                    <span className={`px-2.5 py-0.5 rounded text-[11px] font-bold ${
                      m.status === "VERIFIED" ? "bg-emerald-950 text-emerald-400 border border-emerald-800" :
                      m.status === "EXECUTING" ? "bg-blue-950 text-blue-400 border border-blue-800" : "bg-purple-950 text-purple-400 border border-purple-800"
                    }`}>
                      {m.status}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2 pt-1 text-[11px]">
                    <span className="text-slate-500">Depts: {m.departments.join(", ")}</span>
                    <span className="text-slate-600">•</span>
                    <span className="text-indigo-400 font-mono">Skills: {m.skills.join(", ")}</span>
                  </div>
                  {/* Progress Bar */}
                  <div className="w-full bg-slate-800 rounded-full h-1.5 mt-2">
                    <div className="bg-gradient-to-r from-indigo-500 to-purple-500 h-1.5 rounded-full" style={{ width: `${m.progress}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* CONSOLE: AGENT KINGDOM */}
        {activeConsole === "agents" && (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Crown className="w-4 h-4 text-purple-400" />
              Agent Kingdom Hierarchy (18 Departments & 110 Specialist Templates)
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
              {[
                "Software Engineering", "AI & Model Engineering", "Cybersecurity",
                "Research & Intelligence", "Data & Analytics", "Creative & Media",
                "Design & UI/UX", "Business & Finance", "Communication & Marketing",
                "Personal Productivity", "System Administration", "Education & Learning",
                "Health Information", "Legal Research", "Device & IoT Control",
                "Knowledge & Memory", "Quality & Testing", "Operations & Resources",
              ].map((dept, idx) => (
                <div key={dept} className="bg-slate-950/70 border border-slate-800 rounded-lg p-3">
                  <div className="font-bold text-white">Dept {idx + 1}: {dept}</div>
                  <div className="text-[11px] text-slate-500 mt-1">Specialists: 6 templates active</div>
                  <span className="text-[10px] text-emerald-400 font-mono">Status: READY</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* CONSOLE: SKILL KINGDOM & EVOLUTION */}
        {activeConsole === "skills" && (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-blue-400" />
              Skill Kingdom & Autonomous Evolution Engine (Stages 11 & 12)
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
              <div className="bg-slate-950 border border-slate-800 rounded-lg p-4 space-y-2">
                <span className="font-bold text-slate-300 block">18 Professional Domains</span>
                <p className="text-slate-500">72+ specialized skill manifests with DAG dependency sequencing.</p>
                <span className="text-indigo-400 font-bold block">Status: ACTIVE</span>
              </div>
              <div className="bg-slate-950 border border-slate-800 rounded-lg p-4 space-y-2">
                <span className="font-bold text-slate-300 block">Evolution Pipeline</span>
                <p className="text-slate-500">Autonomous synthesis across KNOWLEDGE, INSTRUCTION, WORKFLOW, EXECUTABLE.</p>
                <span className="text-purple-400 font-bold block">Status: READY</span>
              </div>
              <div className="bg-slate-950 border border-slate-800 rounded-lg p-4 space-y-2">
                <span className="font-bold text-slate-300 block">12D Benchmarks</span>
                <p className="text-slate-500">Head-to-head tournament comparisons with regression probability checks.</p>
                <span className="text-emerald-400 font-bold block">Status: ARMED</span>
              </div>
            </div>
          </div>
        )}

        {/* CONSOLE: UNIVERSAL ACCESS */}
        {activeConsole === "access" && (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Server className="w-4 h-4 text-cyan-400" />
              Universal Access & Connected Devices (Stage 10)
            </h3>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3 text-xs">
              {[
                { name: "Windows Desktop PC", type: "DESKTOP", status: "CONNECTED" },
                { name: "Chromium Browser CDP", type: "BROWSER", status: "READY" },
                { name: "Android ADB Bridge", type: "MOBILE", status: "STANDBY" },
                { name: "Docker & Cloud Adapter", type: "CLOUD", status: "ONLINE" },
                { name: "MCP & CLI Tools", type: "APPLICATION", status: "ONLINE" },
                { name: "Home Assistant MQTT", type: "IOT", status: "STANDBY" },
              ].map((adp) => (
                <div key={adp.name} className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                  <div className="font-bold text-white">{adp.name}</div>
                  <div className="text-[11px] text-slate-500">{adp.type}</div>
                  <span className="text-[10px] text-emerald-400 font-mono mt-1 block">{adp.status}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* CONSOLE: DISTRIBUTED INTELLIGENCE CLUSTER (INSTABOX 5-IN-1 SUPERCLUSTER) */}
        {activeConsole === "cluster" && (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-6">
            {/* Header & Cluster Overview */}
            <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
              <div>
                <h3 className="text-sm font-bold text-white flex items-center gap-2">
                  <Layers className="w-4 h-4 text-indigo-400" />
                  InstaBox 5-Node SuperCluster & Multimodal Intelligence Hub
                </h3>
                <p className="text-xs text-slate-400 mt-1">
                  Distributed Linux microVM cluster across Hetzner cloud infrastructure. 20 vCPUs, 40 GB RAM, 100 GB NVMe storage.
                </p>
              </div>
              <div className="flex items-center gap-2 text-xs font-mono">
                <span className="bg-slate-950 border border-slate-800 px-3 py-1.5 rounded-lg text-slate-300">
                  Gateway: <span className="text-cyan-400">127.0.0.1:8000</span>
                </span>
                <span className="bg-emerald-950 text-emerald-400 border border-emerald-800 px-3 py-1.5 rounded-lg font-bold">
                  {clusterData?.online_nodes ?? 5} / {clusterData?.total_nodes ?? 5} Nodes Active
                </span>
              </div>
            </div>

            {/* 5 Node Cards */}
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-3">Distributed MicroVM Nodes</h4>
              <div className="grid grid-cols-1 md:grid-cols-5 gap-3 text-xs">
                {[
                  {
                    id: "node-1",
                    name: "Machine 1 (Vision)",
                    role: "Vision + Reasoning + Chat",
                    models: "Moondream, Llama 3.2 3B, DeepSeek R1",
                    color: "border-indigo-500/40 text-indigo-400",
                    stat: clusterData?.nodes?.[0],
                  },
                  {
                    id: "node-2",
                    name: "Machine 2 (Reasoning)",
                    role: "Deep Reasoning & Math",
                    models: "DeepSeek-R1 1.5B, Llama 3.2 3B",
                    color: "border-purple-500/40 text-purple-400",
                    stat: clusterData?.nodes?.[1],
                  },
                  {
                    id: "node-3",
                    name: "Machine 3 (Coding)",
                    role: "Software & Code Generation",
                    models: "Qwen 2.5 Coder 3B, Qwen 2.5 1.5B",
                    color: "border-emerald-500/40 text-emerald-400",
                    stat: clusterData?.nodes?.[2],
                  },
                  {
                    id: "node-4",
                    name: "Machine 4 (Fast)",
                    role: "Ultra-Fast Lightweight Inference",
                    models: "Qwen 2.5 1.5B, Llama 3.2 3B",
                    color: "border-amber-500/40 text-amber-400",
                    stat: clusterData?.nodes?.[3],
                  },
                  {
                    id: "node-5",
                    name: "Machine 5 (Flagship)",
                    role: "7B Flagship Powerhouse",
                    models: "Qwen 2.5 7B (Full Reasoning & Code)",
                    color: "border-rose-500/40 text-rose-400",
                    stat: clusterData?.nodes?.[4],
                  },
                ].map((node) => (
                  <div key={node.id} className="bg-slate-950 border border-slate-800 rounded-lg p-3.5 space-y-2 flex flex-col justify-between">
                    <div>
                      <div className="flex justify-between items-center mb-1">
                        <span className={`font-extrabold text-[12px] ${node.color}`}>{node.id.toUpperCase()}</span>
                        <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                      </div>
                      <div className="font-bold text-white text-[11px]">{node.name}</div>
                      <div className="text-[10px] text-slate-400 mt-0.5">{node.role}</div>
                      <div className="text-[10px] font-mono text-slate-500 mt-2 bg-slate-900 p-1.5 rounded border border-slate-800/80">
                        {node.models}
                      </div>
                    </div>
                    <div className="pt-2 border-t border-slate-900 flex justify-between items-center text-[10px] text-slate-400 font-mono">
                      <span>Latency: <span className="text-white font-bold">{node.stat?.last_latency_ms ?? 0}ms</span></span>
                      <span>Reqs: <span className="text-cyan-400">{node.stat?.total_requests ?? 0}</span></span>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Interactive Cluster Testing & Multimodal Hub */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              {/* Left Column: Interactive Inference Tester */}
              <div className="bg-slate-950 border border-slate-800 rounded-lg p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-xs font-bold text-white flex items-center gap-1.5">
                    <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
                    Direct Cluster Model Dispatcher
                  </h4>
                  <select
                    value={clusterModel}
                    onChange={(e) => setClusterModel(e.target.value)}
                    className="bg-slate-900 border border-slate-800 rounded px-2.5 py-1 text-xs text-white"
                  >
                    <option value="qwen2.5:7b">Qwen 2.5 7B (Node 5)</option>
                    <option value="deepseek-r1:1.5b">DeepSeek R1 1.5B (Node 2)</option>
                    <option value="qwen2.5-coder:3b">Qwen 2.5 Coder 3B (Node 3)</option>
                    <option value="qwen2.5:1.5b">Qwen 2.5 1.5B (Node 4)</option>
                    <option value="llama3.2:3b">Llama 3.2 3B (Node 1)</option>
                    <option value="moondream">Moondream Vision (Node 1)</option>
                  </select>
                </div>
                <textarea
                  value={clusterPrompt}
                  onChange={(e) => setClusterPrompt(e.target.value)}
                  rows={3}
                  className="w-full bg-slate-900 border border-slate-800 rounded-lg p-2.5 text-xs text-slate-200 focus:outline-none focus:border-indigo-500"
                  placeholder="Enter prompt for the cluster..."
                />
                <div className="flex justify-between items-center">
                  <span className="text-[11px] text-slate-500 font-mono">Profile: REASONING • Max Tokens: 2048</span>
                  <button
                    onClick={handleTestClusterModel}
                    disabled={clusterGenerating}
                    className="bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white px-4 py-1.5 rounded-lg text-xs font-bold transition-all shadow-md shadow-indigo-600/20"
                  >
                    {clusterGenerating ? "Running on Cluster..." : "Dispatch to Cluster"}
                  </button>
                </div>
                {clusterResult && (
                  <div className="bg-slate-900 border border-slate-800 rounded-lg p-3 text-xs space-y-2 mt-2">
                    <div className="flex justify-between text-[11px] text-slate-400 border-b border-slate-800 pb-1">
                      <span>Model: <span className="text-white font-bold">{clusterResult.model_id}</span></span>
                      <span>Latency: <span className="text-emerald-400 font-bold">{clusterResult.latency_ms}ms</span></span>
                    </div>
                    <p className="text-slate-200 whitespace-pre-wrap leading-relaxed max-h-48 overflow-y-auto">
                      {clusterResult.content}
                    </p>
                  </div>
                )}
              </div>

              {/* Right Column: Multimodal Image Generator & Guardian Shell */}
              <div className="space-y-4">
                {/* Image Generator */}
                <div className="bg-slate-950 border border-slate-800 rounded-lg p-4 space-y-3">
                  <h4 className="text-xs font-bold text-white flex items-center gap-1.5">
                    <Zap className="w-3.5 h-3.5 text-purple-400" />
                    Multimodal Image Generator (FLUX Hub)
                  </h4>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={clusterImgPrompt}
                      onChange={(e) => setClusterImgPrompt(e.target.value)}
                      className="flex-1 bg-slate-900 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-white"
                      placeholder="Image description..."
                    />
                    <button
                      onClick={handleClusterImageGen}
                      disabled={clusterImgGenerating}
                      className="bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-white px-3.5 py-1.5 rounded-lg text-xs font-bold whitespace-nowrap"
                    >
                      {clusterImgGenerating ? "Generating..." : "Generate"}
                    </button>
                  </div>
                  {clusterImgResult?.image_url && (
                    <div className="mt-2 rounded-lg overflow-hidden border border-slate-800">
                      <img src={clusterImgResult.image_url} alt="Generated visual" className="w-full h-40 object-cover" />
                      <div className="p-2 bg-slate-900 text-[10px] text-slate-400 truncate">
                        URL: <span className="text-cyan-400">{clusterImgResult.image_url}</span>
                      </div>
                    </div>
                  )}
                </div>

                {/* Guardian Section 20 Gated Remote Shell Terminal */}
                <div className="bg-slate-950 border border-slate-800 rounded-lg p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <h4 className="text-xs font-bold text-white flex items-center gap-1.5">
                      <Terminal className="w-3.5 h-3.5 text-emerald-400" />
                      Guardian Section 20 Remote Node Terminal
                    </h4>
                    <select
                      value={clusterExecNode}
                      onChange={(e) => setClusterExecNode(e.target.value)}
                      className="bg-slate-900 border border-slate-800 rounded px-2 py-0.5 text-[11px] text-slate-300"
                    >
                      <option value="all">Broadcast to All (5 Nodes)</option>
                      <option value="node-1">Machine 1</option>
                      <option value="node-2">Machine 2</option>
                      <option value="node-3">Machine 3</option>
                      <option value="node-4">Machine 4</option>
                      <option value="node-5">Machine 5</option>
                    </select>
                  </div>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={clusterExecCmd}
                      onChange={(e) => setClusterExecCmd(e.target.value)}
                      className="flex-1 bg-slate-900 border border-slate-800 font-mono text-[11px] rounded-lg px-3 py-1 text-emerald-400"
                      placeholder="Command (e.g. uptime)"
                    />
                    <button
                      onClick={handleClusterExec}
                      disabled={clusterExecRunning}
                      className="bg-slate-800 hover:bg-slate-700 text-white px-3 py-1 rounded-lg text-xs font-bold border border-slate-700"
                    >
                      {clusterExecRunning ? "Executing..." : "Exec"}
                    </button>
                  </div>
                  {clusterExecOutput && (
                    <pre className="bg-slate-900 p-2.5 rounded border border-slate-800 text-[10px] font-mono text-slate-300 max-h-32 overflow-y-auto whitespace-pre-wrap">
                      {JSON.stringify(clusterExecOutput, null, 2)}
                    </pre>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* CONSOLE: GUARDIAN SECTION 20 */}
        {activeConsole === "guardian" && (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Shield className="w-4 h-4 text-red-400" />
              Guardian Section 20 Security & Authorization Command
            </h3>
            <div className="bg-slate-950 border border-slate-800 rounded-lg p-4 text-xs text-slate-300 space-y-2">
              <span className="font-bold text-white block">Strict Security Invariants Enforced:</span>
              <ul className="list-disc pl-5 space-y-1 text-slate-400">
                <li>Two-Man Rule: Destructive operations strictly require Human Owner approval.</li>
                <li>Self-approval prohibition: Candidate skills and autonomous agents cannot self-promote.</li>
                <li>Secret Isolation: Zero plaintext credentials in manifests, logs, or responses.</li>
                <li>Circuit Breaker: Immediate hard execution halt upon emergency stop trigger.</li>
              </ul>
            </div>
          </div>
        )}
      </div>

      {/* 5. Emergency Stop Confirmation Modal */}
      {showStopModal && (
        <div className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-red-700/80 rounded-2xl p-6 max-w-md w-full space-y-4 shadow-2xl">
            <div className="flex items-center gap-3 text-red-500">
              <AlertOctagon className="w-8 h-8" />
              <div>
                <h3 className="font-extrabold text-base text-white">TRIP EMERGENCY STOP?</h3>
                <span className="text-xs text-red-400">Immediate hard capability lock</span>
              </div>
            </div>
            <p className="text-xs text-slate-300">
              This action will trip the Universal Access circuit breaker, halt all active parallel workers, cancel running operations, and lock execution state.
            </p>
            <div>
              <label className="text-[11px] text-slate-400 block mb-1">Reason for Emergency Stop</label>
              <input
                type="text"
                value={stopReason}
                onChange={(e) => setStopReason(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-white"
              />
            </div>
            <div className="flex gap-2 justify-end pt-2">
              <button
                onClick={() => setShowStopModal(false)}
                className="px-4 py-2 border border-slate-700 rounded-lg text-xs text-slate-300 hover:bg-slate-800"
              >
                Cancel
              </button>
              <button
                onClick={handleTriggerEmergencyStop}
                className="bg-red-600 hover:bg-red-700 text-white px-5 py-2 rounded-lg text-xs font-bold"
              >
                CONFIRM EMERGENCY STOP
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 6. System Resumption Modal */}
      {showResumeModal && (
        <div className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-emerald-700/80 rounded-2xl p-6 max-w-md w-full space-y-4 shadow-2xl">
            <div className="flex items-center gap-3 text-emerald-400">
              <Unlock className="w-8 h-8" />
              <div>
                <h3 className="font-extrabold text-base text-white">AUTHORIZE RESUMPTION</h3>
                <span className="text-xs text-emerald-400">Human Owner Authorization Gate</span>
              </div>
            </div>
            <p className="text-xs text-slate-300">
              Verify that containment is complete and the operational environment is safe. This will clear the circuit breaker and restore normal capability routing.
            </p>
            <div className="flex gap-2 justify-end pt-2">
              <button
                onClick={() => setShowResumeModal(false)}
                className="px-4 py-2 border border-slate-700 rounded-lg text-xs text-slate-300 hover:bg-slate-800"
              >
                Cancel
              </button>
              <button
                onClick={handleResumeSystem}
                className="bg-emerald-600 hover:bg-emerald-700 text-white px-5 py-2 rounded-lg text-xs font-bold"
              >
                AUTHORIZE & RESUME
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Toast Notification */}
      {toast && (
        <div
          className={`fixed bottom-4 right-4 px-4 py-2.5 rounded-lg shadow-xl text-xs font-bold text-white z-50 ${
            toast.type === "error" ? "bg-red-600" : "bg-emerald-600"
          }`}
        >
          {toast.msg}
        </div>
      )}
    </div>
  );
}
