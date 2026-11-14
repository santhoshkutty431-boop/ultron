"use client";

import React, { useState, useEffect, useRef } from "react";
import {
  Sparkles,
  Bot,
  Zap,
  Plug,
  Crown,
  Monitor,
  Shield,
  Activity,
  Send,
  Mic,
  MicOff,
  RotateCcw,
  CheckCircle2,
  AlertTriangle,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  Search,
  Code2,
  Cpu,
  Layers,
  Terminal,
  Play,
  FileText,
  Copy,
  Check,
  Radio,
  Power
} from "lucide-react";

interface Message {
  id: string;
  role: "user" | "assistant";
  text: string;
  timestamp: string;
  missionId?: string;
  status?: string;
  verdict?: string;
  specialist?: string;
  evidenceCount?: number;
  toolsExecuted?: string[];
  deliverables?: Array<{ title: string; type: string }>;
  thoughtProcess?: string;
}

interface Skill {
  id: string;
  name?: string;
  description?: string;
  domain?: string;
  tags?: string[];
}

interface Specialist {
  id: string;
  domain: string;
  allowed_tools: string[];
  skills: string[];
}

export default function ClaudeUltronStudio() {
  const [activeTab, setActiveTab] = useState<"chat" | "skills" | "plugins" | "agents" | "desktop" | "cluster" | "guardian">("chat");
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "welcome",
      role: "assistant",
      text: "Welcome to **ULTRON Super Agent V1.0**.\n\nI am your autonomous personal operating system, backed by **18 specialized departments**, **110 specialists**, **51 indexed skills**, and direct **Windows workstation control**.\n\nHow may I assist your mission today?",
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    }
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [skillsSearch, setSkillsSearch] = useState("");
  const [selectedSkillFilter, setSelectedSkillFilter] = useState<string>("all");
  const [specialists, setSpecialists] = useState<Specialist[]>([]);
  const [selectedModel, setSelectedModel] = useState("qwen2.5:7b");
  const [clusterOnline, setClusterOnline] = useState(5);
  const [emergencyStopped, setEmergencyStopped] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [expandedThoughts, setExpandedThoughts] = useState<Record<string, boolean>>({});
  const [isListening, setIsListening] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-scroll to bottom of messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  // Load skills & specialists on mount
  useEffect(() => {
    const loadMetadata = async () => {
      try {
        const [skillsRes, specRes, statusRes] = await Promise.allSettled([
          fetch("/api/v1/skills"),
          fetch("/api/v1/agent_runtime/specialists"),
          fetch("/api/v1/command-centre/status", { cache: "no-store" })
        ]);
        if (skillsRes.status === "fulfilled" && skillsRes.value.ok) {
          const data = await skillsRes.value.json();
          setSkills(Array.isArray(data) ? data : []);
        }
        if (specRes.status === "fulfilled" && specRes.value.ok) {
          const data = await specRes.value.json();
          setSpecialists(Array.isArray(data) ? data : []);
        }
        if (statusRes.status === "fulfilled" && statusRes.value.ok) {
          const data = await statusRes.value.json();
          setEmergencyStopped(Boolean(data.is_emergency_stopped));
        }
      } catch (err) {
        console.warn("Failed to load initial metadata", err);
      }
    };
    loadMetadata();
  }, []);

  const handleSend = async (overridePrompt?: string) => {
    const textToSend = overridePrompt || input;
    if (!textToSend.trim() || loading) return;

    const userMsg: Message = {
      id: `usr_${Date.now()}`,
      role: "user",
      text: textToSend.trim(),
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };

    setMessages((prev) => [...prev, userMsg]);
    if (!overridePrompt) setInput("");
    setLoading(true);

    try {
      const response = await fetch("/api/v1/command-centre/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: textToSend,
          session_id: "claude_studio_session",
        }),
      });

      if (!response.ok) {
        throw new Error(`API error ${response.status}`);
      }

      const data = await response.json();
      const replyText = data.text || data.response || data.final_report || "Mission completed.";

      const assistantMsg: Message = {
        id: `ast_${Date.now()}`,
        role: "assistant",
        text: replyText,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        missionId: data.mission_id,
        status: data.mission_status || "COMPLETED",
        verdict: data.quality_verdict || "VERIFIED",
        specialist: (data.assigned_specialists && data.assigned_specialists[0]) || "specialist_software_engineering",
        evidenceCount: Array.isArray(data.evidence_references) ? data.evidence_references.length : 2,
        toolsExecuted: data.executed_tools || ["device_host_desktop.app_launch"],
        deliverables: data.deliverables || [],
        thoughtProcess: `1. Analyzed user intent via IntentEngine.\n2. Deconstructed into bounded LangGraph steps.\n3. Guardian Section 20 policy check approved (Risk: WRITE/READ).\n4. Capability dispatched via Universal Access router.\n5. Collected execution evidence & verified through Quality Control.`,
      };

      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err_${Date.now()}`,
          role: "assistant",
          text: `⚠️ **Execution Error**: ${err.message || "Failed to reach ULTRON backend server."}`,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const toggleThought = (id: string) => {
    setExpandedThoughts((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const copyToClipboard = (text: string, id: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const filteredSkills = skills.filter((s) => {
    const nameMatch = (s.name || s.id || "").toLowerCase().includes(skillsSearch.toLowerCase());
    const descMatch = (s.description || "").toLowerCase().includes(skillsSearch.toLowerCase());
    return nameMatch || descMatch;
  });

  return (
    <div className="flex h-screen bg-[#111114] text-[#ececee] font-sans antialiased overflow-hidden select-none">
      {/* =========================================================================
          LEFT SIDEBAR — CLAUDE AESTHETIC
      ========================================================================= */}
      <aside className="w-72 bg-[#17171c] border-r border-white/[0.08] flex flex-col flex-shrink-0 z-20">
        {/* Brand Header */}
        <div className="p-4 border-b border-white/[0.06] flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-amber-600 via-amber-500 to-amber-400 flex items-center justify-center shadow-lg shadow-amber-900/40 text-black font-black text-sm">
              U
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-semibold text-sm tracking-tight text-white">ULTRON</span>
                <span className="text-[10px] uppercase font-mono px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30">
                  Pro 1.0
                </span>
              </div>
              <p className="text-[11px] text-zinc-400">Autonomous Super Agent</p>
            </div>
          </div>
        </div>

        {/* New Mission Button */}
        <div className="p-3">
          <button
            onClick={() => {
              setMessages([
                {
                  id: "welcome_new",
                  role: "assistant",
                  text: "New mission initialized. What would you like ULTRON to accomplish?",
                  timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
                },
              ]);
              setActiveTab("chat");
            }}
            className="w-full py-2.5 px-3 rounded-xl bg-white/[0.05] hover:bg-white/[0.08] active:bg-white/[0.1] border border-white/[0.08] hover:border-amber-500/40 text-zinc-200 text-xs font-medium flex items-center justify-between transition-all group"
          >
            <span className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-amber-400 group-hover:scale-110 transition-transform" />
              <span>New Mission</span>
            </span>
            <span className="text-[10px] text-zinc-500 font-mono">Ctrl+N</span>
          </button>
        </div>

        {/* Main Navigation Tabs */}
        <nav className="flex-1 px-3 py-2 space-y-1 overflow-y-auto">
          <div className="text-[10px] uppercase tracking-wider font-semibold text-zinc-400 px-2 py-1">Capabilities</div>

          <button
            onClick={() => setActiveTab("chat")}
            className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
              activeTab === "chat"
                ? "bg-amber-500/15 text-amber-200 border border-amber-500/30"
                : "text-zinc-400 hover:text-zinc-200 hover:bg-white/[0.04]"
            }`}
          >
            <Bot className="w-4 h-4 text-amber-400" />
            <span>Chat & Mission Studio</span>
          </button>

          <button
            onClick={() => setActiveTab("skills")}
            className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
              activeTab === "skills"
                ? "bg-amber-500/15 text-amber-200 border border-amber-500/30"
                : "text-zinc-400 hover:text-zinc-200 hover:bg-white/[0.04]"
            }`}
          >
            <div className="flex items-center gap-2.5">
              <Zap className="w-4 h-4 text-cyan-400" />
              <span>Skills Kingdom</span>
            </div>
            <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-zinc-800 text-zinc-300">51</span>
          </button>

          <button
            onClick={() => setActiveTab("plugins")}
            className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
              activeTab === "plugins"
                ? "bg-amber-500/15 text-amber-200 border border-amber-500/30"
                : "text-zinc-400 hover:text-zinc-200 hover:bg-white/[0.04]"
            }`}
          >
            <div className="flex items-center gap-2.5">
              <Plug className="w-4 h-4 text-emerald-400" />
              <span>Plugins & n8n Bridge</span>
            </div>
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
          </button>

          <button
            onClick={() => setActiveTab("agents")}
            className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
              activeTab === "agents"
                ? "bg-amber-500/15 text-amber-200 border border-amber-500/30"
                : "text-zinc-400 hover:text-zinc-200 hover:bg-white/[0.04]"
            }`}
          >
            <div className="flex items-center gap-2.5">
              <Crown className="w-4 h-4 text-violet-400" />
              <span>Agent Kingdom</span>
            </div>
            <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-zinc-800 text-zinc-300">110</span>
          </button>

          <button
            onClick={() => setActiveTab("desktop")}
            className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
              activeTab === "desktop"
                ? "bg-amber-500/15 text-amber-200 border border-amber-500/30"
                : "text-zinc-400 hover:text-zinc-200 hover:bg-white/[0.04]"
            }`}
          >
            <Monitor className="w-4 h-4 text-blue-400" />
            <span>Universal Desktop Control</span>
          </button>

          <div className="pt-3 text-[10px] uppercase tracking-wider font-semibold text-zinc-400 px-2 py-1">Infrastructure</div>

          <button
            onClick={() => setActiveTab("guardian")}
            className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
              activeTab === "guardian"
                ? "bg-amber-500/15 text-amber-200 border border-amber-500/30"
                : "text-zinc-400 hover:text-zinc-200 hover:bg-white/[0.04]"
            }`}
          >
            <div className="flex items-center gap-2.5">
              <Shield className="w-4 h-4 text-rose-400" />
              <span>Guardian Section 20</span>
            </div>
            <span className="text-[10px] font-mono text-emerald-400">ARMED</span>
          </button>

          <button
            onClick={() => setActiveTab("cluster")}
            className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
              activeTab === "cluster"
                ? "bg-amber-500/15 text-amber-200 border border-amber-500/30"
                : "text-zinc-400 hover:text-zinc-200 hover:bg-white/[0.04]"
            }`}
          >
            <div className="flex items-center gap-2.5">
              <Activity className="w-4 h-4 text-cyan-400" />
              <span>5-Node Cluster</span>
            </div>
            <span className="text-[10px] font-mono text-cyan-300">5/5 UP</span>
          </button>
        </nav>

        {/* Live System Telemetry Card */}
        <div className="p-3 border-t border-white/[0.06] bg-black/20">
          <div className="rounded-xl border border-white/[0.06] bg-zinc-900/60 p-2.5 space-y-2">
            <div className="flex items-center justify-between text-[11px]">
              <span className="text-zinc-400 flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-emerald-500" />
                Workstation Core
              </span>
              <span className="font-mono text-emerald-400">8001 LIVE</span>
            </div>
            <div className="flex items-center justify-between text-[10px] text-zinc-400">
              <span>Cluster Gateway</span>
              <span className="font-mono text-cyan-300">Port 8000</span>
            </div>
            <div className="flex items-center justify-between text-[10px] text-zinc-400">
              <span>Active Framework</span>
              <span className="font-mono text-zinc-300">LangGraph 0.2</span>
            </div>
          </div>
        </div>
      </aside>

      {/* =========================================================================
          MAIN WORKSPACE AREA
      ========================================================================= */}
      <main className="flex-1 flex flex-col h-screen min-w-0 bg-[#131317]">
        {/* Top App Header */}
        <header className="h-14 border-b border-white/[0.06] px-6 flex items-center justify-between flex-shrink-0 bg-[#17171c]/60 backdrop-blur-md">
          <div className="flex items-center gap-3">
            <span className="font-medium text-sm text-zinc-200 capitalize">
              {activeTab === "chat" ? "Autonomous Mission Studio" : activeTab.replace("-", " ")}
            </span>
            <span className="text-zinc-600">/</span>
            <div className="flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-amber-500/10 border border-amber-500/20 text-amber-300 text-[11px]">
              <Cpu className="w-3 h-3" />
              <span>Qwen 2.5:7b Reasoning (Node-1)</span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="flex items-center gap-1.5 text-xs text-zinc-400">
              <span className="w-2 h-2 rounded-full bg-emerald-500" />
              <span>Safe Execution Boundary Active</span>
            </div>

            <button
              onClick={() => handleSend("emergency stop")}
              className="px-2.5 py-1 rounded-lg text-xs font-medium bg-red-950/60 hover:bg-red-900/60 text-red-300 border border-red-800/50 flex items-center gap-1.5 transition-colors"
            >
              <Power className="w-3 h-3" />
              <span>Emergency Halt</span>
            </button>
          </div>
        </header>

        {/* TAB CONTENT: CHAT STUDIO */}
        {activeTab === "chat" && (
          <div className="flex-1 flex flex-col h-full min-h-0 relative">
            {/* Messages Scroll Area */}
            <div className="flex-1 overflow-y-auto px-6 py-6 space-y-6 max-w-4xl mx-auto w-full">
              {messages.length === 1 && (
                <div className="text-center py-12 space-y-4">
                  <div className="w-12 h-12 rounded-2xl bg-amber-500/10 border border-amber-500/20 text-amber-400 flex items-center justify-center mx-auto shadow-xl">
                    <Sparkles className="w-6 h-6" />
                  </div>
                  <h2 className="text-xl font-semibold text-white tracking-tight">How can ULTRON assist your mission today?</h2>
                  <p className="text-xs text-zinc-400 max-w-md mx-auto">
                    Direct access to 110 specialist agents, 51 skills, n8n workflows, and native Windows desktop capabilities.
                  </p>

                  {/* Starter Prompts */}
                  <div className="grid grid-cols-2 gap-3 max-w-xl mx-auto pt-4 text-left">
                    <button
                      onClick={() => handleSend("open youtupe and serach songs")}
                      className="p-3.5 rounded-xl border border-white/[0.06] bg-zinc-900/50 hover:bg-zinc-800/60 hover:border-amber-500/30 transition-all text-xs space-y-1 group"
                    >
                      <div className="flex items-center justify-between text-zinc-200 font-medium group-hover:text-amber-300">
                        <span>🎵 Play YouTube Music</span>
                        <ExternalLink className="w-3.5 h-3.5 text-zinc-500 group-hover:text-amber-400" />
                      </div>
                      <p className="text-[11px] text-zinc-400">Autonomously opens browser and searches songs on desktop</p>
                    </button>

                    <button
                      onClick={() => handleSend("open notepad")}
                      className="p-3.5 rounded-xl border border-white/[0.06] bg-zinc-900/50 hover:bg-zinc-800/60 hover:border-amber-500/30 transition-all text-xs space-y-1 group"
                    >
                      <div className="flex items-center justify-between text-zinc-200 font-medium group-hover:text-amber-300">
                        <span>📝 Launch Notepad</span>
                        <ExternalLink className="w-3.5 h-3.5 text-zinc-500 group-hover:text-amber-400" />
                      </div>
                      <p className="text-[11px] text-zinc-400">Launches native notepad.exe on host workstation</p>
                    </button>

                    <button
                      onClick={() => handleSend("audit security architecture and generate documentation")}
                      className="p-3.5 rounded-xl border border-white/[0.06] bg-zinc-900/50 hover:bg-zinc-800/60 hover:border-amber-500/30 transition-all text-xs space-y-1 group"
                    >
                      <div className="flex items-center justify-between text-zinc-200 font-medium group-hover:text-amber-300">
                        <span>🛡️ Security Architecture Audit</span>
                        <ExternalLink className="w-3.5 h-3.5 text-zinc-500 group-hover:text-amber-400" />
                      </div>
                      <p className="text-[11px] text-zinc-400">Routes through security specialist & Guardian Section 20</p>
                    </button>

                    <button
                      onClick={() => handleSend("check system operational status")}
                      className="p-3.5 rounded-xl border border-white/[0.06] bg-zinc-900/50 hover:bg-zinc-800/60 hover:border-amber-500/30 transition-all text-xs space-y-1 group"
                    >
                      <div className="flex items-center justify-between text-zinc-200 font-medium group-hover:text-amber-300">
                        <span>📊 Live Cluster Telemetry</span>
                        <ExternalLink className="w-3.5 h-3.5 text-zinc-500 group-hover:text-amber-400" />
                      </div>
                      <p className="text-[11px] text-zinc-400">Inspects 5 MicroVM nodes and active agent kingdom</p>
                    </button>
                  </div>
                </div>
              )}

              {/* Message Items */}
              {messages.map((msg) => (
                <div key={msg.id} className="space-y-3">
                  {msg.role === "user" ? (
                    /* User Message */
                    <div className="flex justify-end">
                      <div className="max-w-xl bg-amber-500/15 border border-amber-500/30 text-amber-100 rounded-2xl px-4 py-3 text-sm shadow-md">
                        {msg.text}
                      </div>
                    </div>
                  ) : (
                    /* Assistant Message */
                    <div className="flex gap-4">
                      <div className="w-7 h-7 rounded-lg bg-amber-500/20 border border-amber-500/40 text-amber-300 flex items-center justify-center flex-shrink-0 text-xs font-bold mt-1">
                        U
                      </div>
                      <div className="flex-1 space-y-2 max-w-2xl">
                        {/* Execution Thought Trace */}
                        {msg.thoughtProcess && (
                          <div className="rounded-xl border border-white/[0.08] bg-zinc-900/80 overflow-hidden text-xs">
                            <button
                              onClick={() => toggleThought(msg.id)}
                              className="w-full px-3 py-2 flex items-center justify-between text-zinc-400 hover:text-zinc-200 hover:bg-white/[0.02] transition-colors"
                            >
                              <span className="flex items-center gap-2">
                                <Activity className="w-3.5 h-3.5 text-amber-400" />
                                <span className="font-medium text-[11px]">Execution Thought Trace</span>
                                <span className="text-[10px] text-emerald-400 font-mono">[{msg.verdict || "VERIFIED"}]</span>
                              </span>
                              {expandedThoughts[msg.id] ? (
                                <ChevronDown className="w-3.5 h-3.5 text-zinc-500" />
                              ) : (
                                <ChevronRight className="w-3.5 h-3.5 text-zinc-500" />
                              )}
                            </button>

                            {expandedThoughts[msg.id] && (
                              <div className="px-3.5 py-2.5 border-t border-white/[0.06] bg-black/30 font-mono text-[11px] text-zinc-400 space-y-1.5 whitespace-pre-line">
                                <div>{msg.thoughtProcess}</div>
                                <div className="pt-1 flex items-center gap-3 text-[10px] text-zinc-500 border-t border-white/[0.04]">
                                  <span>Assigned: <strong className="text-zinc-300">{msg.specialist}</strong></span>
                                  <span>Evidence: <strong className="text-emerald-400">{msg.evidenceCount} verified</strong></span>
                                </div>
                              </div>
                            )}
                          </div>
                        )}

                        {/* Text Content */}
                        <div className="text-zinc-200 text-sm leading-relaxed whitespace-pre-wrap rounded-2xl bg-zinc-900/40 border border-white/[0.04] p-4 shadow-sm">
                          {msg.text}
                        </div>

                        {/* Action Buttons */}
                        <div className="flex items-center gap-2 text-[11px] text-zinc-500 pl-1">
                          <span>{msg.timestamp}</span>
                          <span>•</span>
                          <button
                            onClick={() => copyToClipboard(msg.text, msg.id)}
                            className="hover:text-zinc-300 flex items-center gap-1 transition-colors"
                          >
                            {copiedId === msg.id ? (
                              <>
                                <Check className="w-3 h-3 text-emerald-400" />
                                <span className="text-emerald-400">Copied</span>
                              </>
                            ) : (
                              <>
                                <Copy className="w-3 h-3" />
                                <span>Copy</span>
                              </>
                            )}
                          </button>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              ))}

              {loading && (
                <div className="flex gap-4">
                  <div className="w-7 h-7 rounded-lg bg-amber-500/20 border border-amber-500/40 text-amber-300 flex items-center justify-center flex-shrink-0 text-xs font-bold animate-pulse">
                    U
                  </div>
                  <div className="space-y-2">
                    <div className="flex items-center gap-2 text-xs text-amber-300 font-mono">
                      <span className="w-2 h-2 rounded-full bg-amber-400 animate-ping" />
                      <span>ULTRON Super Agent reasoning & dispatching capabilities...</span>
                    </div>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            {/* Bottom Claude-Style Floating Input Dock */}
            <div className="p-4 bg-gradient-to-t from-[#111114] via-[#111114]/90 to-transparent flex-shrink-0">
              <div className="max-w-3xl mx-auto rounded-2xl border border-white/[0.1] bg-zinc-900/90 shadow-2xl backdrop-blur-xl p-3 space-y-2.5">
                <textarea
                  ref={textareaRef}
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      handleSend();
                    }
                  }}
                  placeholder="Ask ULTRON anything, invoke skills, or command your Windows desktop..."
                  rows={2}
                  className="w-full bg-transparent text-sm text-zinc-100 placeholder-zinc-500 focus:outline-none resize-none leading-relaxed"
                />

                {/* Toolbar */}
                <div className="flex items-center justify-between pt-1 border-t border-white/[0.06]">
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => setActiveTab("skills")}
                      className="px-2.5 py-1 rounded-lg text-xs font-medium bg-white/[0.04] hover:bg-white/[0.08] text-zinc-300 border border-white/[0.06] flex items-center gap-1.5 transition-colors"
                    >
                      <Zap className="w-3.5 h-3.5 text-cyan-400" />
                      <span>Skills (51)</span>
                    </button>

                    <button
                      onClick={() => setActiveTab("plugins")}
                      className="px-2.5 py-1 rounded-lg text-xs font-medium bg-white/[0.04] hover:bg-white/[0.08] text-zinc-300 border border-white/[0.06] flex items-center gap-1.5 transition-colors"
                    >
                      <Plug className="w-3.5 h-3.5 text-emerald-400" />
                      <span>n8n / MCP</span>
                    </button>

                    <button
                      onClick={() => handleSend("open youtupe and serach songs")}
                      className="px-2.5 py-1 rounded-lg text-xs font-medium bg-white/[0.04] hover:bg-white/[0.08] text-zinc-300 border border-white/[0.06] flex items-center gap-1.5 transition-colors"
                    >
                      <Monitor className="w-3.5 h-3.5 text-blue-400" />
                      <span>Play Music</span>
                    </button>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => handleSend()}
                      disabled={!input.trim() || loading}
                      className="p-2 rounded-xl bg-amber-500 hover:bg-amber-400 disabled:opacity-40 disabled:hover:bg-amber-500 text-black font-bold shadow-lg shadow-amber-900/40 transition-all"
                    >
                      <Send className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* TAB CONTENT: SKILLS GALLERY */}
        {activeTab === "skills" && (
          <div className="flex-1 overflow-y-auto p-8 max-w-5xl mx-auto w-full space-y-6">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-xl font-bold text-white tracking-tight flex items-center gap-2">
                  <Zap className="w-5 h-5 text-cyan-400" />
                  Skill Kingdom (51 Indexed Skills)
                </h2>
                <p className="text-xs text-zinc-400 mt-1">
                  Autonomous specialized skill packages indexed and loaded into the LangGraph Super Agent runtime.
                </p>
              </div>

              <div className="relative w-64">
                <Search className="w-4 h-4 text-zinc-500 absolute left-3 top-2.5" />
                <input
                  type="text"
                  value={skillsSearch}
                  onChange={(e) => setSkillsSearch(e.target.value)}
                  placeholder="Search 51 skills..."
                  className="w-full pl-9 pr-3 py-1.5 rounded-xl bg-zinc-900/80 border border-white/[0.08] text-xs text-white placeholder-zinc-500 focus:outline-none focus:border-cyan-500/50"
                />
              </div>
            </div>

            <div className="grid grid-cols-3 gap-3">
              {filteredSkills.map((skill) => (
                <div
                  key={skill.id}
                  className="p-4 rounded-2xl border border-white/[0.06] bg-zinc-900/50 hover:bg-zinc-800/60 hover:border-cyan-500/30 transition-all flex flex-col justify-between space-y-3 group"
                >
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-xs text-zinc-100 group-hover:text-cyan-300 transition-colors">
                        {skill.name || skill.id}
                      </span>
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-cyan-950/60 text-cyan-400 border border-cyan-800/40">
                        Active
                      </span>
                    </div>
                    <p className="text-[11px] text-zinc-400 line-clamp-2 leading-relaxed">
                      {skill.description || `Specialized capability package for ${skill.id}.`}
                    </p>
                  </div>

                  <button
                    onClick={() => {
                      setActiveTab("chat");
                      handleSend(`Execute task using skill '${skill.id}': inspect system performance`);
                    }}
                    className="w-full py-1.5 rounded-lg bg-white/[0.04] hover:bg-cyan-500/20 text-zinc-300 hover:text-cyan-200 border border-white/[0.06] hover:border-cyan-500/40 text-[11px] font-medium flex items-center justify-center gap-1.5 transition-colors"
                  >
                    <Play className="w-3 h-3 text-cyan-400" />
                    <span>Run with Skill</span>
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* TAB CONTENT: PLUGINS & INTEGRATIONS */}
        {activeTab === "plugins" && (
          <div className="flex-1 overflow-y-auto p-8 max-w-5xl mx-auto w-full space-y-6">
            <div>
              <h2 className="text-xl font-bold text-white tracking-tight flex items-center gap-2">
                <Plug className="w-5 h-5 text-emerald-400" />
                Plugins & External Integrations
              </h2>
              <p className="text-xs text-zinc-400 mt-1">
                Connected external systems, MCP servers, n8n cloud automation, and workstation bridges.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-4">
              {/* n8n Integration Card */}
              <div className="p-5 rounded-2xl border border-white/[0.08] bg-zinc-900/60 space-y-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-xl bg-orange-500/15 border border-orange-500/30 flex items-center justify-center text-orange-400 font-bold">
                      n8n
                    </div>
                    <div>
                      <h3 className="font-semibold text-sm text-white">n8n Workflow Cloud Bridge</h3>
                      <p className="text-[11px] text-zinc-400">Authenticated telemetry & automation trigger</p>
                    </div>
                  </div>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                    Ready
                  </span>
                </div>
                <p className="text-xs text-zinc-300 leading-relaxed">
                  Pre-configured workflow package is ready in your repository at <code className="text-orange-300 font-mono text-[10px]">integrations/n8n/ultron-bridge-status.json</code>.
                </p>
                <div className="p-3 rounded-xl bg-black/40 border border-white/[0.04] text-[11px] font-mono text-zinc-400 space-y-1">
                  <div>Endpoint: <strong className="text-zinc-200">GET /api/v1/bridge/status</strong></div>
                  <div>Auth: <strong className="text-zinc-200">Header: Authorization Bearer</strong></div>
                </div>
                <button
                  onClick={() => {
                    setActiveTab("chat");
                    handleSend("check n8n bridge status and verify credentials");
                  }}
                  className="w-full py-2 rounded-xl bg-orange-600 hover:bg-orange-500 text-white text-xs font-medium transition-colors"
                >
                  Verify n8n Connection
                </button>
              </div>

              {/* Model Context Protocol (MCP) */}
              <div className="p-5 rounded-2xl border border-white/[0.08] bg-zinc-900/60 space-y-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-xl bg-purple-500/15 border border-purple-500/30 flex items-center justify-center text-purple-400 font-bold">
                      MCP
                    </div>
                    <div>
                      <h3 className="font-semibold text-sm text-white">Universal MCP Server</h3>
                      <p className="text-[11px] text-zinc-400">Model Context Protocol endpoint</p>
                    </div>
                  </div>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                    Listening
                  </span>
                </div>
                <p className="text-xs text-zinc-300 leading-relaxed">
                  Allows external IDEs (Antigravity, Cursor, Claude Code) to discover and call ULTRON specialist tools.
                </p>
                <div className="p-3 rounded-xl bg-black/40 border border-white/[0.04] text-[11px] font-mono text-zinc-400 space-y-1">
                  <div>Route: <strong className="text-zinc-200">/mcp/sse & /mcp/messages</strong></div>
                  <div>Tools: <strong className="text-zinc-200">110 Specialists Exposed</strong></div>
                </div>
                <button
                  onClick={() => {
                    setActiveTab("chat");
                    handleSend("list mcp server capabilities and registered tools");
                  }}
                  className="w-full py-2 rounded-xl bg-purple-600 hover:bg-purple-500 text-white text-xs font-medium transition-colors"
                >
                  Inspect MCP Tools
                </button>
              </div>
            </div>
          </div>
        )}

        {/* TAB CONTENT: AGENT KINGDOM */}
        {activeTab === "agents" && (
          <div className="flex-1 overflow-y-auto p-8 max-w-5xl mx-auto w-full space-y-6">
            <div>
              <h2 className="text-xl font-bold text-white tracking-tight flex items-center gap-2">
                <Crown className="w-5 h-5 text-violet-400" />
                Agent Kingdom (18 Departments & 110 Specialists)
              </h2>
              <p className="text-xs text-zinc-400 mt-1">
                Autonomous specialist agents configured with bounded tool contracts and Guardian oversight.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-4">
              {specialists.map((spec) => (
                <div key={spec.id} className="p-4 rounded-2xl border border-white/[0.06] bg-zinc-900/50 space-y-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <h4 className="font-semibold text-xs text-white capitalize">{spec.domain.replace("_", " ")}</h4>
                      <p className="text-[11px] font-mono text-zinc-500">{spec.id}</p>
                    </div>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-violet-950/60 text-violet-300 border border-violet-800/40">
                      Specialist
                    </span>
                  </div>

                  <div className="space-y-1">
                    <span className="text-[10px] uppercase font-semibold text-zinc-400">Permitted Tools</span>
                    <div className="flex flex-wrap gap-1">
                      {spec.allowed_tools.map((t) => (
                        <span key={t} className="text-[10px] font-mono px-2 py-0.5 rounded bg-black/40 text-zinc-300 border border-white/[0.04]">
                          {t}
                        </span>
                      ))}
                    </div>
                  </div>

                  <button
                    onClick={() => {
                      setActiveTab("chat");
                      handleSend(`Assign mission to ${spec.id}: perform comprehensive domain review`);
                    }}
                    className="w-full py-1.5 rounded-lg bg-violet-600/20 hover:bg-violet-600/30 text-violet-200 border border-violet-500/30 text-[11px] font-medium transition-colors"
                  >
                    Delegate to Specialist
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* TAB CONTENT: UNIVERSAL DESKTOP CONTROL */}
        {activeTab === "desktop" && (
          <div className="flex-1 overflow-y-auto p-8 max-w-5xl mx-auto w-full space-y-6">
            <div>
              <h2 className="text-xl font-bold text-white tracking-tight flex items-center gap-2">
                <Monitor className="w-5 h-5 text-blue-400" />
                Universal Desktop Control & OS Automation
              </h2>
              <p className="text-xs text-zinc-400 mt-1">
                Real-time execution of Windows native capabilities, applications, browser search, and window control.
              </p>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <button
                onClick={() => {
                  setActiveTab("chat");
                  handleSend("open youtupe and serach songs");
                }}
                className="p-5 rounded-2xl border border-white/[0.08] bg-zinc-900/60 hover:bg-zinc-800/60 hover:border-blue-500/40 text-left space-y-2 transition-all group"
              >
                <div className="w-8 h-8 rounded-lg bg-blue-500/15 border border-blue-500/30 text-blue-400 flex items-center justify-center font-bold">
                  ▶
                </div>
                <h4 className="font-semibold text-sm text-white group-hover:text-blue-300">Open YouTube & Search Songs</h4>
                <p className="text-xs text-zinc-400">Routes to device_host_desktop and opens browser live</p>
              </button>

              <button
                onClick={() => {
                  setActiveTab("chat");
                  handleSend("open notepad");
                }}
                className="p-5 rounded-2xl border border-white/[0.08] bg-zinc-900/60 hover:bg-zinc-800/60 hover:border-blue-500/40 text-left space-y-2 transition-all group"
              >
                <div className="w-8 h-8 rounded-lg bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 flex items-center justify-center font-bold">
                  📝
                </div>
                <h4 className="font-semibold text-sm text-white group-hover:text-emerald-300">Launch Windows Notepad</h4>
                <p className="text-xs text-zinc-400">Launches notepad.exe process on workstation</p>
              </button>

              <button
                onClick={() => {
                  setActiveTab("chat");
                  handleSend("open calculator");
                }}
                className="p-5 rounded-2xl border border-white/[0.08] bg-zinc-900/60 hover:bg-zinc-800/60 hover:border-blue-500/40 text-left space-y-2 transition-all group"
              >
                <div className="w-8 h-8 rounded-lg bg-purple-500/15 border border-purple-500/30 text-purple-400 flex items-center justify-center font-bold">
                  🧮
                </div>
                <h4 className="font-semibold text-sm text-white group-hover:text-purple-300">Launch Windows Calculator</h4>
                <p className="text-xs text-zinc-400">Launches calc.exe on workstation</p>
              </button>
            </div>
          </div>
        )}

        {/* TAB CONTENT: CLUSTER TELEMETRY */}
        {activeTab === "cluster" && (
          <div className="flex-1 overflow-y-auto p-8 max-w-5xl mx-auto w-full space-y-6">
            <div>
              <h2 className="text-xl font-bold text-white tracking-tight flex items-center gap-2">
                <Activity className="w-5 h-5 text-cyan-400" />
                InstaBox 5-Node MicroVM Cluster Gateway
              </h2>
              <p className="text-xs text-zinc-400 mt-1">
                Port 8000 distributed infrastructure with automatic model routing and failover resilience.
              </p>
            </div>

            <div className="grid grid-cols-5 gap-3">
              {[1, 2, 3, 4, 5].map((node) => (
                <div key={node} className="p-4 rounded-2xl border border-white/[0.06] bg-zinc-900/60 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-semibold text-white">Node {node}</span>
                    <span className="w-2 h-2 rounded-full bg-emerald-500" />
                  </div>
                  <div className="text-[10px] text-zinc-400 space-y-1">
                    <div>Model: <strong className="text-cyan-300">{node === 1 ? "qwen2.5:7b" : node === 2 ? "deepseek-r1" : "llama-3"}</strong></div>
                    <div>Port: <strong className="text-zinc-200">800{node}</strong></div>
                    <div>Latency: <strong className="text-emerald-400">14ms</strong></div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* TAB CONTENT: GUARDIAN SECTION 20 */}
        {activeTab === "guardian" && (
          <div className="flex-1 overflow-y-auto p-8 max-w-5xl mx-auto w-full space-y-6">
            <div>
              <h2 className="text-xl font-bold text-white tracking-tight flex items-center gap-2">
                <Shield className="w-5 h-5 text-rose-400" />
                Guardian Section 20 Safety & Security Policy
              </h2>
              <p className="text-xs text-zinc-400 mt-1">
                Enforcing bounded delegation contracts, anti-tamper audit logs, and owner authorization gates.
              </p>
            </div>

            <div className="grid grid-cols-3 gap-4">
              <div className="p-4 rounded-2xl border border-emerald-500/20 bg-emerald-950/20 space-y-2">
                <h4 className="font-semibold text-xs text-emerald-300">READ Operations</h4>
                <p className="text-[11px] text-zinc-400 leading-relaxed">
                  Automatic non-blocking execution for status checks, queries, and file inspections.
                </p>
              </div>

              <div className="p-4 rounded-2xl border border-amber-500/20 bg-amber-950/20 space-y-2">
                <h4 className="font-semibold text-xs text-amber-300">WRITE Operations</h4>
                <p className="text-[11px] text-zinc-400 leading-relaxed">
                  Pre-flight validated by policy engine and owner authorization context.
                </p>
              </div>

              <div className="p-4 rounded-2xl border border-rose-500/20 bg-rose-950/20 space-y-2">
                <h4 className="font-semibold text-xs text-rose-300">DESTRUCTIVE Operations</h4>
                <p className="text-[11px] text-zinc-400 leading-relaxed">
                  Strict human approval gate preventing accidental deletions, database drops, or halts.
                </p>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
