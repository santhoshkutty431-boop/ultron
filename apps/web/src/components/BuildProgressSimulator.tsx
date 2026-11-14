"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  GitBranch,
  CheckCircle2,
  AlertTriangle,
  Clock,
  Layers,
  ArrowRight,
  RefreshCw,
  Sliders,
  ZoomIn,
  ZoomOut,
  Maximize2,
  Terminal,
  ShieldAlert,
  ChevronDown,
  ChevronRight,
  Sparkles,
  Info,
  Bug,
} from "lucide-react";
import VisualArchitectureProgression from "./VisualArchitectureProgression";

type ViewMode = "build" | "runtime" | "progression";

interface ComponentItem {
  id: string;
  name: string;
  status: "IDLE" | "ACTIVE" | "DONE" | "ERROR" | "FALLBACK";
  file_path: string | null;
}

interface DependencyItem {
  from: string;
  to: string;
  type: string;
}

interface StageItem {
  id: string;
  name: string;
  stage_number: number;
  status: "NOT_STARTED" | "IN_PROGRESS" | "COMPLETED" | "FAILED" | "BLOCKED";
  completion_pct: number;
  evidence: string | null;
  components: ComponentItem[];
  dependencies: DependencyItem[];
}

interface BuildEventItem {
  id: string;
  stage_id: string;
  component_id: string | null;
  event_type: string;
  state: string;
  message: string;
  source: string;
  file_ref: string | null;
  error_ref: string | null;
  is_simulated: boolean;
  created_at: string | null;
}

export default function BuildProgressSimulator() {
  const [viewMode, setViewMode] = useState<ViewMode>("build");
  const [stages, setStages] = useState<StageItem[]>([]);
  const [events, setEvents] = useState<BuildEventItem[]>([]);
  const [selectedStage, setSelectedStage] = useState<string>("stage_06");
  const [selectedComponent, setSelectedComponent] = useState<ComponentItem | null>(null);
  const [zoomScale, setZoomScale] = useState<number>(1.0);
  const [expandedStages, setExpandedStages] = useState<Record<string, boolean>>({ stage_06: true });
  const [loading, setLoading] = useState<boolean>(false);

  const fetchRoadmap = async () => {
    setLoading(true);
    try {
      const res = await fetch("/api/v1/core/build/roadmap");
      if (res.ok) {
        const data = await res.json();
        setStages(data);
      }
    } catch (e) {
      console.warn("Could not load build roadmap", e);
    } finally {
      setLoading(false);
    }
  };

  const fetchEvents = async () => {
    try {
      const res = await fetch(`/api/v1/core/build/stages/${selectedStage}/events?limit=25`);
      if (res.ok) {
        const data = await res.json();
        setEvents(data);
      }
    } catch (e) {
      console.warn("Could not load build events", e);
    }
  };

  useEffect(() => {
    fetchRoadmap();
    fetchEvents();
    const interval = setInterval(() => {
      fetchRoadmap();
      fetchEvents();
    }, 10000);
    return () => clearInterval(interval);
  }, [selectedStage]);

  const toggleExpand = (stageId: string) => {
    setExpandedStages((prev) => ({ ...prev, [stageId]: !prev[stageId] }));
  };

  const getStatusColor = (st: string) => {
    switch (st) {
      case "COMPLETED":
      case "DONE":
        return "text-emerald-400 bg-emerald-950 border-emerald-800";
      case "IN_PROGRESS":
      case "ACTIVE":
        return "text-blue-400 bg-blue-950 border-blue-800";
      case "FAILED":
      case "ERROR":
        return "text-rose-400 bg-rose-950 border-rose-800";
      case "BLOCKED":
        return "text-amber-400 bg-amber-950 border-amber-800";
      case "FALLBACK":
        return "text-purple-400 bg-purple-950 border-purple-800";
      default:
        return "text-gray-400 bg-surface-900 border-surface-750";
    }
  };

  const getSourceBadge = (src: string, isSim: boolean) => {
    if (isSim || src === "DEMO") {
      return (
        <span className="px-1.5 py-0.5 rounded text-[9px] font-semibold bg-gray-800 text-amber-300 border border-amber-700/50 flex items-center gap-1">
          ⚠ Demo
        </span>
      );
    }
    switch (src) {
      case "TELEMETRY":
        return <span className="px-1.5 py-0.5 rounded text-[9px] font-semibold bg-emerald-950 text-emerald-400 border border-emerald-800">Telemetry</span>;
      case "TEST":
        return <span className="px-1.5 py-0.5 rounded text-[9px] font-semibold bg-blue-950 text-blue-400 border border-blue-800">Test</span>;
      case "GIT":
        return <span className="px-1.5 py-0.5 rounded text-[9px] font-semibold bg-purple-950 text-purple-400 border border-purple-800">Git Commit</span>;
      case "MANUAL":
        return <span className="px-1.5 py-0.5 rounded text-[9px] font-semibold bg-amber-950 text-amber-400 border border-amber-800">Operator</span>;
      default:
        return <span className="px-1.5 py-0.5 rounded text-[9px] font-semibold bg-gray-800 text-gray-300 border border-gray-700">{src}</span>;
    }
  };

  return (
    <div className="space-y-6 select-none">
      <style>{`
        @keyframes movingPulse {
          0% { stroke-dashoffset: 40; }
          100% { stroke-dashoffset: 0; }
        }
        .anim-edge-active {
          stroke-dasharray: 6 4;
          animation: movingPulse 1.2s linear infinite;
        }
        .anim-edge-error {
          animation: movingPulse 0.6s linear infinite;
        }
      `}</style>

      {/* Header Banner */}
      <div className="bg-gradient-to-r from-surface-850 via-surface-900 to-surface-850 border border-surface-800 rounded-xl p-6 shadow-xl relative overflow-hidden">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="p-2 rounded-lg bg-brand-500/10 text-brand-400 border border-brand-500/20">
                <Activity className="w-5 h-5" />
              </span>
              <div>
                <h2 className="text-xl font-bold text-white tracking-tight flex items-center gap-2">
                  ULTRON Build Progression Simulator
                  <span className="text-[10px] uppercase tracking-wider px-2 py-0.5 rounded bg-brand-600/30 text-brand-300 border border-brand-500/30">
                    Permanent Engine
                  </span>
                </h2>
                <p className="text-xs text-gray-400">
                  Visual 14-Stage Development Tree • Real Telemetry Ingestion • Live Architecture & Error Tracing
                </p>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {/* View Mode Toggle */}
            <div className="bg-surface-900 p-1 rounded-lg border border-surface-750 flex gap-1">
              <button
                onClick={() => setViewMode("build")}
                className={`px-3 py-1.5 rounded text-xs font-semibold transition ${
                  viewMode === "build"
                    ? "bg-brand-600 text-white shadow"
                    : "text-gray-400 hover:text-gray-200"
                }`}
              >
                BUILD MODE
              </button>
              <button
                onClick={() => setViewMode("runtime")}
                className={`px-3 py-1.5 rounded text-xs font-semibold transition ${
                  viewMode === "runtime"
                    ? "bg-brand-600 text-white shadow"
                    : "text-gray-400 hover:text-gray-200"
                }`}
              >
                LIVE ARCHITECTURE
              </button>
              <button
                onClick={() => setViewMode("progression")}
                className={`px-3 py-1.5 rounded text-xs font-semibold transition flex items-center gap-1.5 ${
                  viewMode === "progression"
                    ? "bg-brand-600 text-white shadow"
                    : "text-gray-400 hover:text-gray-200"
                }`}
              >
                <Sparkles className="w-3.5 h-3.5 text-amber-400" />
                VISUAL PROGRESSION (14 STEPS)
              </button>
            </div>

            {/* Zoom Controls */}
            <div className="flex items-center bg-surface-900 border border-surface-750 rounded-lg px-2 py-1 gap-1 text-gray-400 text-xs">
              <button onClick={() => setZoomScale(Math.max(0.7, zoomScale - 0.1))} className="p-1 hover:text-white">
                <ZoomOut className="w-3.5 h-3.5" />
              </button>
              <span className="w-8 text-center font-mono text-[11px]">{Math.round(zoomScale * 100)}%</span>
              <button onClick={() => setZoomScale(Math.min(1.5, zoomScale + 0.1))} className="p-1 hover:text-white">
                <ZoomIn className="w-3.5 h-3.5" />
              </button>
              <button onClick={() => setZoomScale(1.0)} className="p-1 hover:text-white ml-1 border-l border-surface-750 pl-2">
                <Maximize2 className="w-3 h-3" />
              </button>
            </div>

            <button
              onClick={() => { fetchRoadmap(); fetchEvents(); }}
              className="p-2 rounded-lg bg-surface-800 hover:bg-surface-750 text-gray-300 transition"
              title="Refresh Simulator"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Global Progress Bar */}
        <div className="mt-6 pt-4 border-t border-surface-800 flex items-center justify-between text-xs text-gray-400">
          <div className="flex items-center gap-2">
            <span className="text-white font-semibold">Development Roadmap:</span>
            <span>5/14 Stages Fully Verified • Stage 6 In Progress</span>
          </div>
          <div className="w-64 bg-surface-950 h-2 rounded-full overflow-hidden border border-surface-800">
            <div className="bg-gradient-to-r from-emerald-500 via-brand-500 to-blue-500 h-full w-[43%]" />
          </div>
        </div>
      </div>

      {/* VIEW MODE 1: BUILD MODE (14-Stage Roadmap & Component Drilldown) */}
      {viewMode === "build" && (
        <div className="space-y-6" style={{ transform: `scale(${zoomScale})`, transformOrigin: "top left" }}>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {stages.map((st) => {
              const isExpanded = !!expandedStages[st.id];
              const isSelected = selectedStage === st.id;
              return (
                <div
                  key={st.id}
                  className={`bg-surface-850 border rounded-xl p-4 transition-all shadow-lg ${
                    isSelected ? "border-brand-500/60 ring-1 ring-brand-500/30" : "border-surface-800 hover:border-surface-750"
                  }`}
                  onClick={() => setSelectedStage(st.id)}
                >
                  <div className="flex items-start justify-between">
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-lg bg-surface-900 border border-surface-750 flex items-center justify-center font-mono font-bold text-xs text-brand-400">
                        {String(st.stage_number).padStart(2, "0")}
                      </div>
                      <div>
                        <div className="text-sm font-bold text-white flex items-center gap-2">
                          {st.name}
                          {st.status === "COMPLETED" && (
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                          )}
                        </div>
                        <div className="text-[11px] text-gray-400 mt-0.5">{st.evidence || "Roadmap milestone"}</div>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-semibold border ${getStatusColor(st.status)}`}>
                        {st.status.replace("_", " ")}
                      </span>
                      {st.components?.length > 0 && (
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            toggleExpand(st.id);
                          }}
                          className="p-1 text-gray-400 hover:text-white"
                        >
                          {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Progress Line */}
                  <div className="mt-3 flex items-center gap-3 text-[10px] text-gray-400 font-mono">
                    <div className="flex-1 bg-surface-950 h-1.5 rounded-full overflow-hidden border border-surface-800">
                      <div
                        className={`h-full ${st.status === "COMPLETED" ? "bg-emerald-400" : "bg-brand-500"}`}
                        style={{ width: `${st.completion_pct}%` }}
                      />
                    </div>
                    <span>{st.completion_pct}%</span>
                  </div>

                  {/* Expanded Subcomponent Tree (Stage 6) */}
                  {isExpanded && st.components?.length > 0 && (
                    <div className="mt-4 pt-3 border-t border-surface-800 space-y-2">
                      <div className="text-[10px] uppercase font-semibold text-gray-400 tracking-wider">
                        Stage Components ({st.components.length} submodules)
                      </div>
                      <div className="grid grid-cols-1 gap-1.5 max-h-64 overflow-y-auto pr-1">
                        {st.components.map((c) => (
                          <div
                            key={c.id}
                            onClick={(e) => {
                              e.stopPropagation();
                              setSelectedComponent(c);
                            }}
                            className={`p-2 rounded-lg border text-xs flex items-center justify-between cursor-pointer transition ${
                              selectedComponent?.id === c.id
                                ? "bg-brand-500/10 border-brand-500/40 text-white"
                                : "bg-surface-900 border-surface-750 text-gray-300 hover:bg-surface-800"
                            }`}
                          >
                            <div className="flex items-center gap-2 truncate">
                              <span
                                className={`w-2 h-2 rounded-full ${
                                  c.status === "DONE"
                                    ? "bg-emerald-400"
                                    : c.status === "ACTIVE"
                                    ? "bg-blue-400 animate-pulse"
                                    : c.status === "ERROR"
                                    ? "bg-rose-400"
                                    : "bg-gray-500"
                                }`}
                              />
                              <span className="font-medium truncate">{c.name}</span>
                            </div>
                            <span className={`px-1.5 py-0.2 rounded text-[9px] font-mono border ${getStatusColor(c.status)}`}>
                              {c.status}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Component Diagnostic & Error Inspector Drawer */}
          {selectedComponent && (
            <div className="bg-surface-850 border border-brand-500/40 rounded-xl p-5 shadow-2xl relative">
              <button
                onClick={() => setSelectedComponent(null)}
                className="absolute top-4 right-4 text-gray-400 hover:text-white text-xs"
              >
                ✕ Close
              </button>
              <h3 className="text-sm font-bold text-white flex items-center gap-2">
                <Info className="w-4 h-4 text-brand-400" />
                Component Inspector: {selectedComponent.name}
              </h3>
              <div className="mt-2 text-xs text-gray-400 space-y-1">
                <div><span className="text-gray-300 font-semibold">Identifier:</span> <code className="text-brand-300">{selectedComponent.id}</code></div>
                <div><span className="text-gray-300 font-semibold">Source Path:</span> <code className="text-gray-200">{selectedComponent.file_path || "In-memory"}</code></div>
                <div><span className="text-gray-300 font-semibold">Current State:</span> <span className={`px-2 py-0.5 rounded text-[10px] font-mono border ${getStatusColor(selectedComponent.status)}`}>{selectedComponent.status}</span></div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* VIEW MODE 2: LIVE ARCHITECTURE MODE */}
      {viewMode === "runtime" && (
        <div className="bg-surface-850 border border-surface-800 rounded-xl p-6 shadow-xl space-y-6">
          <div>
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <GitBranch className="w-4 h-4 text-brand-400" />
              Runtime Dataflow & Subsystem Communication
            </h3>
            <p className="text-xs text-gray-400">
              Interactive visualization of active reasoning, tool proposal, Section 20 policy gating, and execution dispatch.
            </p>
          </div>

          {/* SVG Visual Flow Diagram */}
          <div className="w-full bg-surface-950 border border-surface-800 rounded-xl p-6 overflow-x-auto flex justify-center">
            <svg width="860" height="260" viewBox="0 0 860 260" className="text-xs">
              <defs>
                <marker id="arrow" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                  <path d="M 0 0 L 10 5 L 0 10 z" fill="#6366f1" />
                </marker>
                <marker id="arrow-green" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                  <path d="M 0 0 L 10 5 L 0 10 z" fill="#10b981" />
                </marker>
              </defs>

              {/* Node 1: User Request */}
              <rect x="20" y="90" width="100" height="50" rx="8" fill="#1e1b4b" stroke="#6366f1" strokeWidth="2" />
              <text x="70" y="115" fill="#ffffff" textAnchor="middle" fontWeight="bold">User Input</text>
              <text x="70" y="130" fill="#a5b4fc" textAnchor="middle" fontSize="10">Request Stream</text>

              {/* Line 1 -> 2 */}
              <line x1="120" y1="115" x2="160" y2="115" stroke="#6366f1" strokeWidth="2" markerEnd="url(#arrow)" className="anim-edge-active" />

              {/* Node 2: ULTRON CORE */}
              <rect x="160" y="70" width="130" height="90" rx="10" fill="#0f172a" stroke="#38bdf8" strokeWidth="2" />
              <text x="225" y="100" fill="#38bdf8" textAnchor="middle" fontWeight="bold" fontSize="13">ULTRON CORE</text>
              <text x="225" y="120" fill="#94a3b8" textAnchor="middle" fontSize="10">Intent & Policies</text>
              <text x="225" y="140" fill="#10b981" textAnchor="middle" fontSize="9">● Sovereign Head</text>

              {/* Line 2 -> 3 */}
              <line x1="290" y1="115" x2="330" y2="115" stroke="#6366f1" strokeWidth="2" markerEnd="url(#arrow)" className="anim-edge-active" />

              {/* Node 3: Model Router */}
              <rect x="330" y="90" width="110" height="50" rx="8" fill="#1e293b" stroke="#64748b" strokeWidth="1.5" />
              <text x="385" y="113" fill="#ffffff" textAnchor="middle" fontWeight="bold">Model Router</text>
              <text x="385" y="128" fill="#94a3b8" textAnchor="middle" fontSize="10">8 Task Profiles</text>

              {/* Line 3 -> 4 */}
              <line x1="440" y1="115" x2="480" y2="115" stroke="#6366f1" strokeWidth="2" markerEnd="url(#arrow)" className="anim-edge-active" />

              {/* Node 4: Skill Handler */}
              <rect x="480" y="90" width="110" height="50" rx="8" fill="#1e293b" stroke="#64748b" strokeWidth="1.5" />
              <text x="535" y="113" fill="#ffffff" textAnchor="middle" fontWeight="bold">Skill Handler</text>
              <text x="535" y="128" fill="#94a3b8" textAnchor="middle" fontSize="10">51 Skills</text>

              {/* Line 4 -> 5 */}
              <line x1="590" y1="115" x2="630" y2="115" stroke="#6366f1" strokeWidth="2" markerEnd="url(#arrow)" className="anim-edge-active" />

              {/* Node 5: Connectors Hub */}
              <rect x="630" y="90" width="120" height="50" rx="8" fill="#1e293b" stroke="#64748b" strokeWidth="1.5" />
              <text x="690" y="113" fill="#ffffff" textAnchor="middle" fontWeight="bold">Connectors Hub</text>
              <text x="690" y="128" fill="#94a3b8" textAnchor="middle" fontSize="10">Section 20 Gate</text>

              {/* Line 5 -> Execution */}
              <line x1="750" y1="115" x2="790" y2="115" stroke="#10b981" strokeWidth="2" markerEnd="url(#arrow-green)" className="anim-edge-active" />

              {/* Node 6: Execution */}
              <rect x="790" y="90" width="60" height="50" rx="8" fill="#064e3b" stroke="#10b981" strokeWidth="1.5" />
              <text x="820" y="120" fill="#a7f3d0" textAnchor="middle" fontWeight="bold">EXEC</text>

              {/* Return Loop: Execution -> Observation -> Core */}
              <path d="M 820 140 L 820 210 L 225 210 L 225 160" fill="none" stroke="#10b981" strokeWidth="2" strokeDasharray="5 3" markerEnd="url(#arrow-green)" />
              <text x="520" y="200" fill="#10b981" textAnchor="middle" fontSize="10" fontWeight="bold">Observation & Verification Feedback Loop</text>
            </svg>
          </div>
        </div>
      )}

      {/* VIEW MODE 3: VISUAL ARCHITECTURE PROGRESSION (14 STEPS) */}
      {viewMode === "progression" && <VisualArchitectureProgression />}

      {/* Real Event Log Panel */}
      <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 shadow-xl space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Terminal className="w-4 h-4 text-emerald-400" />
            <h3 className="text-sm font-bold text-white">Immutable Build & Telemetry Log</h3>
          </div>
          <span className="text-[11px] text-gray-400">Latest 25 events</span>
        </div>

        <div className="space-y-2 max-h-64 overflow-y-auto">
          {events.length === 0 ? (
            <div className="p-4 text-center text-xs text-gray-500">
              No build events logged for this stage yet. Run automated tests or stage activities to generate events.
            </div>
          ) : (
            events.map((ev) => (
              <div key={ev.id} className="bg-surface-900 border border-surface-750 p-2.5 rounded-lg text-xs flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 truncate">
                  <span className="text-gray-500 font-mono text-[10px]">
                    {ev.created_at ? new Date(ev.created_at).toLocaleTimeString() : "—"}
                  </span>
                  {getSourceBadge(ev.source, ev.is_simulated)}
                  <span className="text-white font-medium truncate">{ev.message}</span>
                </div>
                <div className="flex items-center gap-2 flex-shrink-0">
                  {ev.file_ref && <code className="text-[10px] text-gray-400 font-mono">{ev.file_ref}</code>}
                  <span className={`px-1.5 py-0.2 rounded text-[9px] font-mono border ${getStatusColor(ev.state)}`}>
                    {ev.state}
                  </span>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
