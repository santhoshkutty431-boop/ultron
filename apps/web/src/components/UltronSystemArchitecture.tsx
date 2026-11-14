"use client";

import React, { useState, useEffect } from "react";
import {
  Shield,
  Activity,
  Bot,
  Database,
  Cpu,
  Lock,
  ChevronLeft,
  ChevronRight,
  Play,
  Pause,
  Layers,
  Sparkles,
  Info,
  Server,
  Smartphone,
  Globe,
  Radio,
  Monitor,
} from "lucide-react";

interface NodeDetail {
  icon: string;
  title: string;
  pill: string;
  pillColor: string;
  stage: string;
  risk: string;
  desc: string;
}

const NODE_DETAILS: Record<string, NodeDetail> = {
  ui: {
    icon: "UI",
    title: "Owner Conversational Interface (Chat & Voice)",
    pill: "INGRESS",
    pillColor: "bg-blue-100 text-blue-800",
    stage: "Stage 1 & 9",
    risk: "Read-Stream",
    desc: "Next.js web dashboard using browser speech recognition for mic input and browser/OS speechSynthesis voices for spoken replies. Voice controls support English, Indian English, and Tamil; speech services and installed voices vary by browser and device.",
  },
  edge: {
    icon: "ED",
    title: "Edge Layer Security & API Gateway",
    pill: "PERIMETER",
    pillColor: "bg-blue-100 text-blue-800",
    stage: "Stage 4 & 7",
    risk: "Boundary Guard",
    desc: "Provides Web Application Firewall (WAF), distributed denial-of-service (DDoS) mitigation, per-owner rate limiting, and SSL/TLS termination protecting backend services.",
  },
  auth: {
    icon: "AU",
    title: "Owner Identity & Token Verification",
    pill: "SECURITY",
    pillColor: "bg-blue-100 text-blue-800",
    stage: "Stage 1",
    risk: "Zero-Trust",
    desc: "Cryptographic bearer token verification and session manager enforcing strict single-owner root control over ULTRON.",
  },
  api: {
    icon: "API",
    title: "Backend FastAPI Gateway",
    pill: "ROUTING",
    pillColor: "bg-blue-100 text-blue-800",
    stage: "Stage 1–10",
    risk: "Authenticated",
    desc: "Central FastAPI REST and WebSocket router exposing mission control, conversational streaming, device registry, and evaluation endpoints.",
  },
  ultron: {
    icon: "UL",
    title: "ULTRON: Central Root Super Agent Authority",
    pill: "SOLE ROOT",
    pillColor: "bg-emerald-100 text-emerald-800",
    stage: "Stage 6 & 7",
    risk: "Sovereign",
    desc: "The sole central Super Agent authority in the entire architecture. Decomposes objectives into LangGraph mission DAGs, assigns domain work to the 18 departments, oversees incident repairs, and retains sovereign decision rights.",
  },
  guardian: {
    icon: "GD",
    title: "Guardian Security & Policy Engine",
    pill: "SECTION 20",
    pillColor: "bg-blue-100 text-blue-800",
    stage: "Stage 7.1",
    risk: "Enforcer",
    desc: "Independent policy engine evaluating connector identity, tool ID, risk level (READ, WRITE, DESTRUCTIVE), and mission authorization. Rejects unverified operations independently.",
  },
  approval: {
    icon: "HI",
    title: "Human Confirmation Queue",
    pill: "CRITICAL",
    pillColor: "bg-red-100 text-red-800",
    stage: "Stage 7.1 & 10",
    risk: "DESTRUCTIVE GATE",
    desc: "Mandatory human-in-the-loop gate for any destructive operation (file deletion, app uninstall, storage wipe, process kill, production deployment). Cannot be bypassed by agents.",
  },
  observability: {
    icon: "OB",
    title: "Observational Agent & System Telemetry",
    pill: "READ-ONLY",
    pillColor: "bg-sky-100 text-sky-800",
    stage: "Stage 9",
    risk: "Zero-Action",
    desc: "Strictly read-only observer monitoring agent prompts, tool execution latencies, and hardware telemetry (CPU, RAM, GPU, Disk). Implements capacity backpressure during heavy load.",
  },
  cost: {
    icon: "CT",
    title: "Token Velocity & Financial Cost Tracker",
    pill: "BUDGET",
    pillColor: "bg-emerald-100 text-emerald-800",
    stage: "Stage 9",
    risk: "Hard Ceilings",
    desc: "Real-time token velocity accounting across local and frontier models, tracking mission costs and enforcing strict spending budget ceilings.",
  },
  dept_sys: {
    icon: "SA",
    title: "Department: System Administration",
    pill: "DEPARTMENT",
    pillColor: "bg-emerald-100 text-emerald-800",
    stage: "Stage 9",
    risk: "Bounded",
    desc: "One of 18 Agent Kingdom departments. Coordinates DevOps engineers, site reliability specialists, and incident recovery workers.",
  },
  dept_iot: {
    icon: "DI",
    title: "Department: Device & IoT",
    pill: "DEPARTMENT",
    pillColor: "bg-emerald-100 text-emerald-800",
    stage: "Stage 9",
    risk: "Bounded",
    desc: "Directs embedded developers, Android ADB operators, and smart home automation specialists to interface with real-world physical and mobile hardware.",
  },
  dept_apps: {
    icon: "SE",
    title: "Department: Software Engineering",
    pill: "DEPARTMENT",
    pillColor: "bg-emerald-100 text-emerald-800",
    stage: "Stage 9",
    risk: "Bounded",
    desc: "Coordinates full-stack developers, API integration specialists, and MCP tool developers across missions.",
  },
  pii: {
    icon: "PI",
    title: "PII Redaction & Credential Masking Guard",
    pill: "PRIVACY",
    pillColor: "bg-blue-100 text-blue-800",
    stage: "Stage 7.1",
    risk: "Zero-Leak",
    desc: "Scrubs sensitive tokens, passwords, and private data before prompts reach LLM engines. Ensures credentials are encrypted at rest with AES-256 Fernet and never logged in plaintext.",
  },
  eval: {
    icon: "EV",
    title: "Agent Evaluation Engine (18 Dimensions)",
    pill: "BENCHMARK",
    pillColor: "bg-emerald-100 text-emerald-800",
    stage: "Stage 9",
    risk: "Quality Gate",
    desc: "Evaluates specialist output across 18 quality dimensions: goal alignment, instruction adherence, hallucination detection, security compliance, latency, and reliability.",
  },
  models: {
    icon: "LL",
    title: "Stage 5 Model Provider Layer (Replaceable)",
    pill: "INFERENCE",
    pillColor: "bg-amber-100 text-amber-800",
    stage: "Stage 5",
    risk: "Non-Authoritative",
    desc: "Replaceable reasoning engines. ULTRON can route prompts to local self-hosted open-weights (Ollama, vLLM) or frontier cloud models (Gemini, Claude, GPT). Models are reasoning engines, never root authorities.",
  },
  memory: {
    icon: "M6",
    title: "Stage 8: Advanced 6-Core Memory System",
    pill: "PERSISTENCE",
    pillColor: "bg-purple-100 text-purple-800",
    stage: "Stage 8",
    risk: "Isolated",
    desc: "Six interconnected persistent memory systems: User Memory (profile/style), Project Memory (codebase), Procedural Memory (skills), Episodic Memory (past missions), Semantic Knowledge (RAG vectors), and Working Execution Memory (checkpoints).",
  },
  router: {
    icon: "CR",
    title: "Capability Router & Risk Gate",
    pill: "GATEWAY",
    pillColor: "bg-indigo-100 text-indigo-800",
    stage: "Stage 10",
    risk: "Guardian Boundary",
    desc: "Routes execution requests to appropriate device adapters after validating capabilities, checking device availability, verifying permission profiles, and gating destructive operations.",
  },
  adp_desktop: {
    icon: "DK",
    title: "Stage 10.A: Desktop Access Adapter",
    pill: "OS ACCESS",
    pillColor: "bg-slate-100 text-slate-800",
    stage: "Stage 10",
    risk: "Host Controlled",
    desc: "Provides Windows, Linux, and macOS OS control: launching applications, listing/managing processes, file and directory manipulation, screen capture, and mouse/keyboard automation.",
  },
  adp_browser: {
    icon: "BR",
    title: "Stage 10.B: Browser Access Adapter",
    pill: "WEB AUTOMATION",
    pillColor: "bg-slate-100 text-slate-800",
    stage: "Stage 10",
    risk: "Session Sandboxed",
    desc: "Chromium and Firefox browser discovery, CDP / Playwright session management, authenticated tab navigation, element interaction, form fills, and data extraction.",
  },
  adp_mobile: {
    icon: "MB",
    title: "Stage 10.C: Mobile Access Adapter (Android ADB)",
    pill: "MOBILE ACCESS",
    pillColor: "bg-slate-100 text-slate-800",
    stage: "Stage 10",
    risk: "Device Gated",
    desc: "Discovers connected Android devices via ADB, inspects/installs packages, executes shell commands, captures screens, simulates touch/swipe gestures, and receives notifications.",
  },
  adp_cloud: {
    icon: "CL",
    title: "Stage 10.D: Cloud Infrastructure Access Adapter",
    pill: "INFRASTRUCTURE",
    pillColor: "bg-slate-100 text-slate-800",
    stage: "Stage 10",
    risk: "Cloud Gated",
    desc: "Interfaces with AWS, GCP, Azure, Hetzner, Docker, and Kubernetes. Inspects cloud resource status, monitors health, queries logs, and triggers verified container deployments.",
  },
  adp_apps: {
    icon: "AP",
    title: "Stage 10.E: Application & Service Integration Adapter",
    pill: "SERVICES",
    pillColor: "bg-slate-100 text-slate-800",
    stage: "Stage 10",
    risk: "Manifest Gated",
    desc: "Discovers local desktop apps, connects to external REST and GraphQL APIs, connects to third-party MCP servers, dispatches webhooks, and executes approved CLI utilities.",
  },
  adp_iot: {
    icon: "IT",
    title: "Stage 10.F: IoT & Smart Home Access Adapter",
    pill: "HARDWARE / IOT",
    pillColor: "bg-slate-100 text-slate-800",
    stage: "Stage 10",
    risk: "Physical Safety",
    desc: "Connects to MQTT brokers and Home Assistant (WebSocket & REST). Discovers smart devices, streams telemetry (temperature, motion, power), and gates physical actuator control.",
  },
};

const STAGE_CONFIGS: Record<number, { title: string; active: string[] }> = {
  1: { title: "Stage 1: Foundation & Auth Gateway", active: ["ui", "auth", "api"] },
  2: { title: "Stage 2: Connectors Hub & Tools", active: ["ui", "auth", "api", "router", "adp_apps"] },
  3: { title: "Stage 3: Multi-Tool Workflows", active: ["ui", "auth", "api", "router", "adp_apps", "adp_desktop"] },
  4: { title: "Stage 4: Edge Layer Security", active: ["ui", "edge", "auth", "api", "router", "adp_apps", "adp_desktop"] },
  5: { title: "Stage 5: Model Provider Layer", active: ["ui", "edge", "auth", "api", "models", "router", "adp_apps"] },
  6: { title: "Stage 6: ULTRON Super Agent Core", active: ["ui", "edge", "auth", "api", "ultron", "models", "router"] },
  7: { title: "Stage 7: LangGraph Super Agent Runtime", active: ["ui", "edge", "auth", "api", "ultron", "guardian", "approval", "models", "router"] },
  8: { title: "Stage 8: Advanced 6-Core Memory", active: ["ui", "edge", "auth", "api", "ultron", "guardian", "approval", "models", "memory", "router"] },
  9: { title: "Stage 9: Kingdom Management & 18 Depts", active: ["ui", "edge", "auth", "api", "ultron", "guardian", "approval", "observability", "cost", "dept_sys", "dept_iot", "dept_apps", "pii", "eval", "models", "memory", "router"] },
  10: { title: "Stage 10: Universal Device & Service Access", active: ["ui", "edge", "auth", "api", "ultron", "guardian", "approval", "observability", "cost", "dept_sys", "dept_iot", "dept_apps", "pii", "eval", "models", "memory", "router", "adp_desktop", "adp_browser", "adp_mobile", "adp_cloud", "adp_apps", "adp_iot"] },
};

export default function UltronSystemArchitecture() {
  const [viewMode, setViewMode] = useState<"full" | "stages" | "security">("full");
  const [selectedNodeId, setSelectedNodeId] = useState<string>("ultron");
  const [currentStage, setCurrentStage] = useState<number>(10);
  const [isStagePlaying, setIsStagePlaying] = useState<boolean>(false);
  const [isFlowActive, setIsFlowActive] = useState<boolean>(true);

  useEffect(() => {
    let timer: any = null;
    if (isStagePlaying) {
      timer = setInterval(() => {
        setCurrentStage((prev) => (prev < 10 ? prev + 1 : 1));
      }, 2500);
    }
    return () => clearInterval(timer);
  }, [isStagePlaying]);

  const activeStageConfig = STAGE_CONFIGS[currentStage];
  const activeNodesSet = new Set(
    viewMode === "stages"
      ? activeStageConfig.active
      : Object.keys(NODE_DETAILS)
  );

  const selectedNode = NODE_DETAILS[selectedNodeId] || NODE_DETAILS["ultron"];

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-xl overflow-hidden flex flex-col">
      {/* Top Header */}
      <div className="bg-slate-50/90 border-b border-slate-200 px-6 py-4 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-600 via-indigo-600 to-slate-900 text-white flex items-center justify-center font-bold shadow-md shadow-blue-500/20">
            <Cpu className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-base font-black text-slate-900 tracking-tight">
                ULTRON VISUAL SYSTEM ARCHITECTURE
              </h2>
              <span className="text-xs bg-emerald-100 text-emerald-800 font-mono px-2 py-0.5 rounded-full font-bold border border-emerald-200">
                Stage 10 Active
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Sole Root Authority • LangGraph DAG • 18 Departments • Universal Access Layer
            </p>
          </div>
        </div>

        {/* View Mode Switcher */}
        <div className="flex items-center gap-2 flex-wrap">
          <div className="flex items-center bg-white border border-slate-200 rounded-xl p-1 shadow-sm text-xs font-semibold">
            <button
              onClick={() => setViewMode("full")}
              className={`px-3 py-1.5 rounded-lg transition ${
                viewMode === "full"
                  ? "bg-blue-600 text-white shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Full Topology
            </button>
            <button
              onClick={() => setViewMode("stages")}
              className={`px-3 py-1.5 rounded-lg transition ${
                viewMode === "stages"
                  ? "bg-blue-600 text-white shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Stage Evolution (1–10)
            </button>
            <button
              onClick={() => {
                setViewMode("security");
                setSelectedNodeId("guardian");
              }}
              className={`px-3 py-1.5 rounded-lg transition ${
                viewMode === "security"
                  ? "bg-blue-600 text-white shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Guardian Risk Flow
            </button>
          </div>

          <button
            onClick={() => setIsFlowActive(!isFlowActive)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${
              isFlowActive
                ? "bg-blue-50 border-blue-200 text-blue-700 hover:bg-blue-100"
                : "bg-slate-100 border-slate-200 text-slate-500 hover:bg-slate-200"
            }`}
          >
            <span className={`w-2 h-2 rounded-full ${isFlowActive ? "bg-blue-500 animate-pulse" : "bg-slate-400"}`}></span>
            {isFlowActive ? "Flow Active" : "Flow Paused"}
          </button>
        </div>
      </div>

      {/* Stage Evolution Stepper (Only in Stages Mode) */}
      {viewMode === "stages" && (
        <div className="bg-blue-50/60 border-b border-blue-100 px-6 py-2.5 flex flex-col md:flex-row items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2">
            <button
              onClick={() => setCurrentStage((prev) => (prev > 1 ? prev - 1 : 10))}
              className="p-1 rounded-lg hover:bg-blue-100 text-blue-700 border border-blue-200 transition"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="font-mono font-bold text-blue-900 px-3 py-1 bg-white rounded-lg border border-blue-200">
              Stage {currentStage}: {activeStageConfig.title}
            </span>
            <button
              onClick={() => setCurrentStage((prev) => (prev < 10 ? prev + 1 : 1))}
              className="p-1 rounded-lg hover:bg-blue-100 text-blue-700 border border-blue-200 transition"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
            <button
              onClick={() => setIsStagePlaying(!isStagePlaying)}
              className={`flex items-center gap-1 px-3 py-1 rounded-lg text-white font-semibold transition ${
                isStagePlaying ? "bg-amber-500 hover:bg-amber-600" : "bg-blue-600 hover:bg-blue-700"
              }`}
            >
              {isStagePlaying ? <Pause className="w-3.5 h-3.5 fill-white" /> : <Play className="w-3.5 h-3.5 fill-white" />}
              {isStagePlaying ? "Pause" : "Auto-Play"}
            </button>
          </div>

          <div className="flex items-center gap-1 font-mono text-[11px]">
            {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((s) => (
              <button
                key={s}
                onClick={() => setCurrentStage(s)}
                className={`px-2 py-0.5 rounded transition ${
                  s === currentStage
                    ? "bg-blue-600 text-white font-bold"
                    : s < currentStage
                    ? "bg-blue-100 text-blue-800"
                    : "bg-white text-slate-400 border border-slate-200"
                }`}
              >
                S{s}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* SVG Canvas Board */}
      <div
        className="relative w-full overflow-x-auto p-6 flex items-center justify-center min-h-[760px] select-none"
        style={{
          backgroundColor: "#f8fafc",
          backgroundImage:
            "linear-gradient(to right, #e2e8f0 1px, transparent 1px), linear-gradient(to bottom, #e2e8f0 1px, transparent 1px)",
          backgroundSize: "24px 24px",
        }}
      >
        <svg width="1200" height="840" viewBox="0 0 1200 840" className="overflow-visible text-xs">
          <defs>
            <marker id="arr-blue" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#3b82f6" />
            </marker>
            <marker id="arr-emerald" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#10b981" />
            </marker>
            <marker id="arr-amber" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#f59e0b" />
            </marker>
            <marker id="arr-purple" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#8b5cf6" />
            </marker>
            <marker id="arr-red" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#ef4444" />
            </marker>
          </defs>

          {/* Dotted Agent Kingdom Enclosure */}
          <rect
            x="340"
            y="265"
            width="520"
            height="225"
            rx="16"
            fill="rgba(236, 253, 245, 0.45)"
            stroke="#10b981"
            strokeWidth="2"
            strokeDasharray="6 6"
            opacity={activeNodesSet.has("ultron") ? 1 : 0.2}
          />
          <text
            x="355"
            y="285"
            fill="#047857"
            fontWeight="bold"
            fontSize="10.5"
            letterSpacing="0.5"
            opacity={activeNodesSet.has("ultron") ? 1 : 0.2}
          >
            AGENT KINGDOM ORCHESTRATION ENCLOSURE (STAGE 7 + 9)
          </text>

          {/* Universal Access Enclosure */}
          <rect
            x="80"
            y="640"
            width="1040"
            height="180"
            rx="16"
            fill="rgba(248, 250, 252, 0.95)"
            stroke="#94a3b8"
            strokeWidth="1.8"
            opacity={activeNodesSet.has("adp_desktop") ? 1 : 0.2}
          />
          <rect
            x="80"
            y="640"
            width="1040"
            height="26"
            rx="16"
            fill="#f1f5f9"
            opacity={activeNodesSet.has("adp_desktop") ? 1 : 0.2}
          />
          <text
            x="600"
            y="658"
            fill="#334155"
            fontWeight="bold"
            fontSize="11.5"
            textAnchor="middle"
            letterSpacing="0.5"
            opacity={activeNodesSet.has("adp_desktop") ? 1 : 0.2}
          >
            STAGE 10: UNIVERSAL DEVICE & SERVICE ACCESS LAYER (CAPABILITY-ROUTED)
          </text>

          {/* ================= CONNECTORS ================= */}
          <g opacity={isFlowActive ? 1 : 0.7}>
            {/* UI to Edge */}
            {activeNodesSet.has("edge") && (
              <path
                d="M 600 58 L 600 85"
                fill="none"
                stroke="#3b82f6"
                strokeWidth="2"
                markerEnd="url(#arr-blue)"
                strokeDasharray={isFlowActive ? "6 4" : "none"}
              />
            )}
            {/* Edge to Auth */}
            {activeNodesSet.has("edge") && activeNodesSet.has("auth") && (
              <path
                d="M 715 113 L 795 113"
                fill="none"
                stroke="#3b82f6"
                strokeWidth="2"
                markerEnd="url(#arr-blue)"
              />
            )}
            {/* Edge to API */}
            {activeNodesSet.has("edge") && activeNodesSet.has("api") && (
              <path
                d="M 600 142 L 600 170"
                fill="none"
                stroke="#3b82f6"
                strokeWidth="2"
                markerEnd="url(#arr-blue)"
              />
            )}
            {/* API to ULTRON */}
            {activeNodesSet.has("api") && activeNodesSet.has("ultron") && (
              <path
                d="M 600 216 L 600 298"
                fill="none"
                stroke="#10b981"
                strokeWidth="2.5"
                markerEnd="url(#arr-emerald)"
              />
            )}
            {/* ULTRON to Guardian */}
            {activeNodesSet.has("ultron") && activeNodesSet.has("guardian") && (
              <path
                d="M 500 326 L 250 326"
                fill="none"
                stroke="#3b82f6"
                strokeWidth="2"
                markerEnd="url(#arr-blue)"
              />
            )}
            {/* Guardian to Approval */}
            {activeNodesSet.has("guardian") && activeNodesSet.has("approval") && (
              <path
                d="M 190 353 L 190 395"
                fill="none"
                stroke="#ef4444"
                strokeWidth="1.8"
                markerEnd="url(#arr-red)"
              />
            )}
            {/* Observability */}
            {activeNodesSet.has("observability") && (
              <>
                <path
                  d="M 340 420 L 280 420 L 280 460"
                  fill="none"
                  stroke="#0ea5e9"
                  strokeWidth="1.8"
                  markerEnd="url(#arr-blue)"
                />
                <path
                  d="M 190 545 L 190 575"
                  fill="none"
                  stroke="#10b981"
                  strokeWidth="1.8"
                  markerEnd="url(#arr-emerald)"
                />
              </>
            )}
            {/* ULTRON to Departments */}
            {activeNodesSet.has("dept_sys") && (
              <path
                d="M 540 353 L 540 400 L 410 400 L 410 420"
                fill="none"
                stroke="#10b981"
                strokeWidth="1.8"
                markerEnd="url(#arr-emerald)"
              />
            )}
            {activeNodesSet.has("dept_iot") && (
              <path
                d="M 600 353 L 600 420"
                fill="none"
                stroke="#10b981"
                strokeWidth="1.8"
                markerEnd="url(#arr-emerald)"
              />
            )}
            {activeNodesSet.has("dept_apps") && (
              <path
                d="M 660 353 L 660 400 L 790 400 L 790 420"
                fill="none"
                stroke="#10b981"
                strokeWidth="1.8"
                markerEnd="url(#arr-emerald)"
              />
            )}
            {/* ULTRON to Memory */}
            {activeNodesSet.has("memory") && (
              <path
                d="M 860 326 L 915 326"
                fill="none"
                stroke="#8b5cf6"
                strokeWidth="2.2"
                markerEnd="url(#arr-purple)"
              />
            )}
            {/* PII to Eval to Models */}
            {activeNodesSet.has("pii") && (
              <>
                <path
                  d="M 700 265 L 700 210 L 915 210"
                  fill="none"
                  stroke="#3b82f6"
                  strokeWidth="1.8"
                  markerEnd="url(#arr-blue)"
                />
                <path
                  d="M 990 234 L 990 260"
                  fill="none"
                  stroke="#10b981"
                  strokeWidth="1.8"
                  markerEnd="url(#arr-emerald)"
                />
                <path
                  d="M 990 308 L 990 338"
                  fill="none"
                  stroke="#f59e0b"
                  strokeWidth="1.8"
                  markerEnd="url(#arr-amber)"
                />
                <path
                  d="M 860 368 L 915 368"
                  fill="none"
                  stroke="#f59e0b"
                  strokeWidth="2"
                  markerEnd="url(#arr-amber)"
                />
              </>
            )}
            {/* Departments to Router */}
            {activeNodesSet.has("router") && (
              <>
                <path
                  d="M 410 480 L 410 525 L 560 525 L 560 550"
                  fill="none"
                  stroke="#10b981"
                  strokeWidth="1.8"
                  markerEnd="url(#arr-emerald)"
                />
                <path
                  d="M 600 480 L 600 550"
                  fill="none"
                  stroke="#10b981"
                  strokeWidth="1.8"
                  markerEnd="url(#arr-emerald)"
                />
                <path
                  d="M 790 480 L 790 525 L 640 525 L 640 550"
                  fill="none"
                  stroke="#10b981"
                  strokeWidth="1.8"
                  markerEnd="url(#arr-emerald)"
                />
                {/* Router to Adapters */}
                <path
                  d="M 500 580 L 165 580 L 165 680"
                  fill="none"
                  stroke="#3b82f6"
                  strokeWidth="1.8"
                  markerEnd="url(#arr-blue)"
                />
                <path
                  d="M 540 605 L 335 605 L 335 680"
                  fill="none"
                  stroke="#3b82f6"
                  strokeWidth="1.8"
                  markerEnd="url(#arr-blue)"
                />
                <path
                  d="M 580 605 L 510 605 L 510 680"
                  fill="none"
                  stroke="#3b82f6"
                  strokeWidth="1.8"
                  markerEnd="url(#arr-blue)"
                />
                <path
                  d="M 620 605 L 685 605 L 685 680"
                  fill="none"
                  stroke="#3b82f6"
                  strokeWidth="1.8"
                  markerEnd="url(#arr-blue)"
                />
                <path
                  d="M 660 605 L 860 605 L 860 680"
                  fill="none"
                  stroke="#3b82f6"
                  strokeWidth="1.8"
                  markerEnd="url(#arr-blue)"
                />
                <path
                  d="M 700 580 L 1035 580 L 1035 680"
                  fill="none"
                  stroke="#3b82f6"
                  strokeWidth="1.8"
                  markerEnd="url(#arr-blue)"
                />
              </>
            )}
          </g>

          {/* ================= NODES ================= */}

          {/* 1. UI */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("ui")}
            opacity={activeNodesSet.has("ui") ? 1 : 0.2}
          >
            <rect
              x="505"
              y="12"
              width="190"
              height="46"
              rx="10"
              fill="#dbeafe"
              stroke={selectedNodeId === "ui" ? "#2563eb" : "#93c5fd"}
              strokeWidth={selectedNodeId === "ui" ? 2.5 : 1.8}
            />
            <text x="600" y="32" fill="#1e3a8a" textAnchor="middle" fontWeight="bold" fontSize="11.5">
              Owner Conversational UI
            </text>
            <text x="600" y="47" fill="#2563eb" textAnchor="middle" fontSize="10">
              Chat / Voice / Web Dashboard
            </text>
          </g>

          {/* 2. Edge Layer */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("edge")}
            opacity={activeNodesSet.has("edge") ? 1 : 0.2}
          >
            <rect
              x="485"
              y="85"
              width="230"
              height="56"
              rx="10"
              fill="#bfdbfe"
              stroke={selectedNodeId === "edge" ? "#2563eb" : "#60a5fa"}
              strokeWidth={selectedNodeId === "edge" ? 2.5 : 2}
            />
            <text x="600" y="108" fill="#1e3a8a" textAnchor="middle" fontWeight="bold" fontSize="12">
              Edge Layer Security
            </text>
            <text x="600" y="126" fill="#1e40af" textAnchor="middle" fontSize="9.5">
              WAF • DDoS Mitigation • Rate Limiter
            </text>
          </g>

          {/* 3. Auth */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("auth")}
            opacity={activeNodesSet.has("auth") ? 1 : 0.2}
          >
            <rect
              x="795"
              y="85"
              width="190"
              height="56"
              rx="10"
              fill="#dbeafe"
              stroke={selectedNodeId === "auth" ? "#2563eb" : "#93c5fd"}
              strokeWidth={selectedNodeId === "auth" ? 2.5 : 1.8}
            />
            <text x="890" y="108" fill="#1e3a8a" textAnchor="middle" fontWeight="bold" fontSize="11.5">
              Owner Authentication
            </text>
            <text x="890" y="126" fill="#2563eb" textAnchor="middle" fontSize="9.5">
              Bearer Tokens • Signatures
            </text>
          </g>

          {/* 4. API */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("api")}
            opacity={activeNodesSet.has("api") ? 1 : 0.2}
          >
            <rect
              x="530"
              y="170"
              width="140"
              height="46"
              rx="10"
              fill="#dbeafe"
              stroke={selectedNodeId === "api" ? "#2563eb" : "#93c5fd"}
              strokeWidth={selectedNodeId === "api" ? 2.5 : 1.8}
            />
            <text x="600" y="193" fill="#1e3a8a" textAnchor="middle" fontWeight="bold" fontSize="12.5">
              API Gateway
            </text>
            <text x="600" y="208" fill="#2563eb" textAnchor="middle" fontSize="9.5">
              FastAPI REST / WS
            </text>
          </g>

          {/* 5. ULTRON Root Super Agent */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("ultron")}
            opacity={activeNodesSet.has("ultron") ? 1 : 0.2}
          >
            <rect
              x="490"
              y="298"
              width="220"
              height="55"
              rx="12"
              fill="#dcfce7"
              stroke={selectedNodeId === "ultron" ? "#059669" : "#10b981"}
              strokeWidth={selectedNodeId === "ultron" ? 3 : 2.2}
            />
            <text x="600" y="321" fill="#065f46" textAnchor="middle" fontWeight="900" fontSize="13">
              ULTRON ROOT SUPER AGENT
            </text>
            <text x="600" y="339" fill="#047857" textAnchor="middle" fontWeight="bold" fontSize="10">
              JARVIS Persona • LangGraph DAG
            </text>
          </g>

          {/* 6. Guardian Service */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("guardian")}
            opacity={activeNodesSet.has("guardian") ? 1 : 0.2}
          >
            <rect
              x="125"
              y="300"
              width="130"
              height="52"
              rx="10"
              fill="#dbeafe"
              stroke={selectedNodeId === "guardian" ? "#2563eb" : "#3b82f6"}
              strokeWidth={selectedNodeId === "guardian" ? 2.5 : 2}
            />
            <text x="190" y="322" fill="#1e3a8a" textAnchor="middle" fontWeight="bold" fontSize="11.5">
              Guardian Service
            </text>
            <text x="190" y="338" fill="#2563eb" textAnchor="middle" fontSize="9.5">
              Section 20 Policies
            </text>
          </g>

          {/* 7. Approval Queue */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("approval")}
            opacity={activeNodesSet.has("approval") ? 1 : 0.2}
          >
            <rect
              x="115"
              y="395"
              width="150"
              height="46"
              rx="8"
              fill="#fee2e2"
              stroke={selectedNodeId === "approval" ? "#b91c1c" : "#f87171"}
              strokeWidth={selectedNodeId === "approval" ? 2.5 : 1.8}
            />
            <text x="190" y="416" fill="#991b1b" textAnchor="middle" fontWeight="bold" fontSize="11">
              Human Approval
            </text>
            <text x="190" y="430" fill="#b91c1c" textAnchor="middle" fontSize="9">
              DESTRUCTIVE Action Gate
            </text>
          </g>

          {/* 8. Observability */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("observability")}
            opacity={activeNodesSet.has("observability") ? 1 : 0.2}
          >
            <rect
              x="95"
              y="460"
              width="190"
              height="85"
              rx="10"
              fill="#ffffff"
              stroke={selectedNodeId === "observability" ? "#0284c7" : "#94a3b8"}
              strokeWidth={selectedNodeId === "observability" ? 2.5 : 1.8}
            />
            <rect x="95" y="460" width="190" height="20" rx="10" fill="#f1f5f9" />
            <text x="190" y="474" textAnchor="middle" fontWeight="bold" fontSize="10.5" fill="#1e293b">
              Observational Telemetry
            </text>
            <rect x="100" y="486" width="87" height="52" rx="6" fill="#ecfdf5" stroke="#a7f3d0" />
            <text x="143" y="504" textAnchor="middle" fontSize="8.5" fontWeight="bold" fill="#047857">
              Read-Only
            </text>
            <text x="143" y="516" textAnchor="middle" fontSize="8" fill="#065f46">
              Prompts / Tools
            </text>
            <text x="143" y="527" textAnchor="middle" fontSize="8" fill="#065f46">
              Turn Latency
            </text>

            <rect x="192" y="486" width="87" height="52" rx="6" fill="#e0f2fe" stroke="#bae6fd" />
            <text x="235" y="504" textAnchor="middle" fontSize="8.5" fontWeight="bold" fill="#0369a1">
              Hardware
            </text>
            <text x="235" y="516" textAnchor="middle" fontSize="8" fill="#0284c7">
              CPU, RAM, GPU
            </text>
            <text x="235" y="527" textAnchor="middle" fontSize="8" fill="#0284c7">
              Backpressure
            </text>
          </g>

          {/* 9. Cost Tracker */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("cost")}
            opacity={activeNodesSet.has("cost") ? 1 : 0.2}
          >
            <rect
              x="120"
              y="575"
              width="140"
              height="44"
              rx="8"
              fill="#dcfce7"
              stroke={selectedNodeId === "cost" ? "#059669" : "#86efac"}
              strokeWidth={selectedNodeId === "cost" ? 2.5 : 1.8}
            />
            <text x="190" y="596" fill="#065f46" textAnchor="middle" fontWeight="bold" fontSize="11">
              Cost & Token Tracker
            </text>
            <text x="190" y="610" fill="#047857" textAnchor="middle" fontSize="9">
              Velocity & Budget Caps
            </text>
          </g>

          {/* 10. Departments */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("dept_sys")}
            opacity={activeNodesSet.has("dept_sys") ? 1 : 0.2}
          >
            <rect
              x="355"
              y="420"
              width="110"
              height="58"
              rx="8"
              fill="#dcfce7"
              stroke={selectedNodeId === "dept_sys" ? "#059669" : "#86efac"}
              strokeWidth={selectedNodeId === "dept_sys" ? 2.5 : 1.8}
            />
            <text x="410" y="442" fill="#065f46" textAnchor="middle" fontWeight="bold" fontSize="10.5">
              System Admin
            </text>
            <text x="410" y="456" fill="#047857" textAnchor="middle" fontSize="9">
              DevOps & SRE
            </text>
            <text x="410" y="468" fill="#047857" textAnchor="middle" fontSize="8.5">
              Incident Recovery
            </text>
          </g>

          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("dept_iot")}
            opacity={activeNodesSet.has("dept_iot") ? 1 : 0.2}
          >
            <rect
              x="545"
              y="420"
              width="110"
              height="58"
              rx="8"
              fill="#dcfce7"
              stroke={selectedNodeId === "dept_iot" ? "#059669" : "#86efac"}
              strokeWidth={selectedNodeId === "dept_iot" ? 2.5 : 1.8}
            />
            <text x="600" y="442" fill="#065f46" textAnchor="middle" fontWeight="bold" fontSize="10.5">
              Device & IoT
            </text>
            <text x="600" y="456" fill="#047857" textAnchor="middle" fontSize="9">
              Embedded Core
            </text>
            <text x="600" y="468" fill="#047857" textAnchor="middle" fontSize="8.5">
              Hardware Control
            </text>
          </g>

          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("dept_apps")}
            opacity={activeNodesSet.has("dept_apps") ? 1 : 0.2}
          >
            <rect
              x="735"
              y="420"
              width="110"
              height="58"
              rx="8"
              fill="#dcfce7"
              stroke={selectedNodeId === "dept_apps" ? "#059669" : "#86efac"}
              strokeWidth={selectedNodeId === "dept_apps" ? 2.5 : 1.8}
            />
            <text x="790" y="442" fill="#065f46" textAnchor="middle" fontWeight="bold" fontSize="10.5">
              Engineering
            </text>
            <text x="790" y="456" fill="#047857" textAnchor="middle" fontSize="9">
              Full-Stack & APIs
            </text>
            <text x="790" y="468" fill="#047857" textAnchor="middle" fontSize="8.5">
              Tool Integrations
            </text>
          </g>

          {/* 11. PII Redaction */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("pii")}
            opacity={activeNodesSet.has("pii") ? 1 : 0.2}
          >
            <rect
              x="915"
              y="186"
              width="150"
              height="48"
              rx="8"
              fill="#dbeafe"
              stroke={selectedNodeId === "pii" ? "#2563eb" : "#93c5fd"}
              strokeWidth={selectedNodeId === "pii" ? 2.5 : 1.8}
            />
            <text x="990" y="208" fill="#1e3a8a" textAnchor="middle" fontWeight="bold" fontSize="11">
              PII & Secret Guard
            </text>
            <text x="990" y="223" fill="#2563eb" textAnchor="middle" fontSize="9.5">
              Zero Plaintext Leakage
            </text>
          </g>

          {/* 12. Evaluation Suite */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("eval")}
            opacity={activeNodesSet.has("eval") ? 1 : 0.2}
          >
            <rect
              x="915"
              y="260"
              width="150"
              height="48"
              rx="8"
              fill="#dcfce7"
              stroke={selectedNodeId === "eval" ? "#059669" : "#86efac"}
              strokeWidth={selectedNodeId === "eval" ? 2.5 : 1.8}
            />
            <text x="990" y="282" fill="#065f46" textAnchor="middle" fontWeight="bold" fontSize="11">
              Agent Evaluation Suite
            </text>
            <text x="990" y="297" fill="#047857" textAnchor="middle" fontSize="9.5">
              18 Quality Categories
            </text>
          </g>

          {/* 13. Model Provider Layer */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("models")}
            opacity={activeNodesSet.has("models") ? 1 : 0.2}
          >
            <rect
              x="915"
              y="338"
              width="250"
              height="62"
              rx="10"
              fill="#fef3c7"
              stroke={selectedNodeId === "models" ? "#d97706" : "#f59e0b"}
              strokeWidth={selectedNodeId === "models" ? 2.5 : 1.8}
              strokeDasharray="4 4"
            />
            <text x="1040" y="356" fill="#78350f" textAnchor="middle" fontWeight="bold" fontSize="11">
              STAGE 5 MODEL PROVIDER LAYER
            </text>
            <rect x="925" y="363" width="110" height="30" rx="5" fill="#fef9c3" stroke="#facc15" />
            <text x="980" y="382" textAnchor="middle" fontSize="9.5" fontWeight="bold" fill="#854d0e">
              Self-Hosted LLMs
            </text>
            <rect x="1045" y="363" width="110" height="30" rx="5" fill="#fef9c3" stroke="#facc15" />
            <text x="1100" y="382" textAnchor="middle" fontSize="9.5" fontWeight="bold" fill="#854d0e">
              Frontier Cloud LLMs
            </text>
          </g>

          {/* 14. Stage 8 Memory Core */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("memory")}
            opacity={activeNodesSet.has("memory") ? 1 : 0.2}
          >
            <rect
              x="915"
              y="425"
              width="250"
              height="150"
              rx="12"
              fill="#f3e8ff"
              stroke={selectedNodeId === "memory" ? "#9333ea" : "#a855f7"}
              strokeWidth={selectedNodeId === "memory" ? 2.5 : 2}
            />
            <rect x="915" y="425" width="250" height="22" rx="12" fill="#e9d5ff" />
            <text x="1040" y="440" textAnchor="middle" fontWeight="bold" fontSize="10.5" fill="#581c87">
              STAGE 8: ADVANCED 6-CORE MEMORY
            </text>

            <rect x="925" y="454" width="110" height="32" rx="5" fill="#ffffff" stroke="#c084fc" />
            <text x="980" y="469" textAnchor="middle" fontSize="8.5" fontWeight="bold" fill="#6b21a8">
              1. User Memory
            </text>
            <text x="980" y="479" textAnchor="middle" fontSize="7.5" fill="#7e22ce">
              Preferences & Style
            </text>

            <rect x="1045" y="454" width="110" height="32" rx="5" fill="#ffffff" stroke="#c084fc" />
            <text x="1100" y="469" textAnchor="middle" fontSize="8.5" fontWeight="bold" fill="#6b21a8">
              2. Project Memory
            </text>
            <text x="1100" y="479" textAnchor="middle" fontSize="7.5" fill="#7e22ce">
              Codebase Context
            </text>

            <rect x="925" y="492" width="110" height="32" rx="5" fill="#ffffff" stroke="#c084fc" />
            <text x="980" y="507" textAnchor="middle" fontSize="8.5" fontWeight="bold" fill="#6b21a8">
              3. Procedural
            </text>
            <text x="980" y="517" textAnchor="middle" fontSize="7.5" fill="#7e22ce">
              Skills & Workflows
            </text>

            <rect x="1045" y="492" width="110" height="32" rx="5" fill="#ffffff" stroke="#c084fc" />
            <text x="1100" y="507" textAnchor="middle" fontSize="8.5" fontWeight="bold" fill="#6b21a8">
              4. Episodic
            </text>
            <text x="1100" y="517" textAnchor="middle" fontSize="7.5" fill="#7e22ce">
              Past Runs & Outcomes
            </text>

            <rect x="925" y="530" width="110" height="32" rx="5" fill="#ffffff" stroke="#c084fc" />
            <text x="980" y="545" textAnchor="middle" fontSize="8.5" fontWeight="bold" fill="#6b21a8">
              5. Semantic RAG
            </text>
            <text x="980" y="555" textAnchor="middle" fontSize="7.5" fill="#7e22ce">
              Doc Vectors
            </text>

            <rect x="1045" y="530" width="110" height="32" rx="5" fill="#ffffff" stroke="#c084fc" />
            <text x="1100" y="545" textAnchor="middle" fontSize="8.5" fontWeight="bold" fill="#6b21a8">
              6. Working State
            </text>
            <text x="1100" y="555" textAnchor="middle" fontSize="7.5" fill="#7e22ce">
              Checkpoints & Threads
            </text>
          </g>

          {/* 15. Capability Router */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("router")}
            opacity={activeNodesSet.has("router") ? 1 : 0.2}
          >
            <rect
              x="500"
              y="550"
              width="200"
              height="50"
              rx="10"
              fill="#e0e7ff"
              stroke={selectedNodeId === "router" ? "#4338ca" : "#6366f1"}
              strokeWidth={selectedNodeId === "router" ? 2.5 : 2}
            />
            <text x="600" y="571" fill="#312e81" textAnchor="middle" fontWeight="bold" fontSize="11.5">
              Capability Router
            </text>
            <text x="600" y="587" fill="#4338ca" textAnchor="middle" fontSize="9.5">
              Risk Gate: READ • WRITE • DESTRUCTIVE
            </text>
          </g>

          {/* 16. Stage 10 Adapters */}
          
          {/* Adapter A: Desktop */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("adp_desktop")}
            opacity={activeNodesSet.has("adp_desktop") ? 1 : 0.2}
          >
            <rect
              x="100"
              y="680"
              width="135"
              height="125"
              rx="10"
              fill="#ffffff"
              stroke={selectedNodeId === "adp_desktop" ? "#2563eb" : "#cbd5e1"}
              strokeWidth={selectedNodeId === "adp_desktop" ? 2.5 : 1.8}
            />
            <rect x="100" y="680" width="135" height="24" rx="10" fill="#f8fafc" />
            <text x="167" y="696" textAnchor="middle" fontWeight="bold" fontSize="10.5" fill="#1e293b">
              A. Desktop Access
            </text>
            <rect x="108" y="710" width="119" height="20" rx="4" fill="#f1f5f9" />
            <text x="167" y="724" textAnchor="middle" fontSize="8.5" fill="#334155">
              Windows, Linux, macOS
            </text>
            <rect x="108" y="736" width="119" height="20" rx="4" fill="#f1f5f9" />
            <text x="167" y="750" textAnchor="middle" fontSize="8.5" fill="#334155">
              App & Process Control
            </text>
            <rect x="108" y="762" width="119" height="30" rx="4" fill="#f1f5f9" />
            <text x="167" y="775" textAnchor="middle" fontSize="8" fill="#334155">
              Screen Capture / Vision
            </text>
            <text x="167" y="786" textAnchor="middle" fontSize="8" fill="#334155">
              Keyboard & Mouse
            </text>
          </g>

          {/* Adapter B: Browser */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("adp_browser")}
            opacity={activeNodesSet.has("adp_browser") ? 1 : 0.2}
          >
            <rect
              x="265"
              y="680"
              width="140"
              height="125"
              rx="10"
              fill="#ffffff"
              stroke={selectedNodeId === "adp_browser" ? "#2563eb" : "#cbd5e1"}
              strokeWidth={selectedNodeId === "adp_browser" ? 2.5 : 1.8}
            />
            <rect x="265" y="680" width="140" height="24" rx="10" fill="#f8fafc" />
            <text x="335" y="696" textAnchor="middle" fontWeight="bold" fontSize="10.5" fill="#1e293b">
              B. Browser Access
            </text>
            <rect x="273" y="710" width="124" height="20" rx="4" fill="#f1f5f9" />
            <text x="335" y="724" textAnchor="middle" fontSize="8.5" fill="#334155">
              Chromium & Firefox CDP
            </text>
            <rect x="273" y="736" width="124" height="20" rx="4" fill="#f1f5f9" />
            <text x="335" y="750" textAnchor="middle" fontSize="8.5" fill="#334155">
              Auth Sessions & Tabs
            </text>
            <rect x="273" y="762" width="124" height="30" rx="4" fill="#f1f5f9" />
            <text x="335" y="775" textAnchor="middle" fontSize="8" fill="#334155">
              DOM Selection / Forms
            </text>
            <text x="335" y="786" textAnchor="middle" fontSize="8" fill="#334155">
              Playwright Automator
            </text>
          </g>

          {/* Adapter C: Mobile */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("adp_mobile")}
            opacity={activeNodesSet.has("adp_mobile") ? 1 : 0.2}
          >
            <rect
              x="435"
              y="680"
              width="145"
              height="125"
              rx="10"
              fill="#ffffff"
              stroke={selectedNodeId === "adp_mobile" ? "#2563eb" : "#cbd5e1"}
              strokeWidth={selectedNodeId === "adp_mobile" ? 2.5 : 1.8}
            />
            <rect x="435" y="680" width="145" height="24" rx="10" fill="#f8fafc" />
            <text x="507" y="696" textAnchor="middle" fontWeight="bold" fontSize="10.5" fill="#1e293b">
              C. Mobile Access
            </text>
            <rect x="443" y="710" width="129" height="20" rx="4" fill="#f1f5f9" />
            <text x="507" y="724" textAnchor="middle" fontSize="8.5" fill="#334155">
              Android ADB Bridge
            </text>
            <rect x="443" y="736" width="129" height="20" rx="4" fill="#f1f5f9" />
            <text x="507" y="750" textAnchor="middle" fontSize="8.5" fill="#334155">
              Package & Shell Control
            </text>
            <rect x="443" y="762" width="129" height="30" rx="4" fill="#f1f5f9" />
            <text x="507" y="775" textAnchor="middle" fontSize="8" fill="#334155">
              Touch / Swipe / Gestures
            </text>
            <text x="507" y="786" textAnchor="middle" fontSize="8" fill="#334155">
              Screenshot & Notifications
            </text>
          </g>

          {/* Adapter D: Cloud */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("adp_cloud")}
            opacity={activeNodesSet.has("adp_cloud") ? 1 : 0.2}
          >
            <rect
              x="610"
              y="680"
              width="145"
              height="125"
              rx="10"
              fill="#ffffff"
              stroke={selectedNodeId === "adp_cloud" ? "#2563eb" : "#cbd5e1"}
              strokeWidth={selectedNodeId === "adp_cloud" ? 2.5 : 1.8}
            />
            <rect x="610" y="680" width="145" height="24" rx="10" fill="#f8fafc" />
            <text x="682" y="696" textAnchor="middle" fontWeight="bold" fontSize="10.5" fill="#1e293b">
              D. Cloud Access
            </text>
            <rect x="618" y="710" width="129" height="20" rx="4" fill="#f1f5f9" />
            <text x="682" y="724" textAnchor="middle" fontSize="8.5" fill="#334155">
              AWS, GCP, Azure SDKs
            </text>
            <rect x="618" y="736" width="129" height="20" rx="4" fill="#f1f5f9" />
            <text x="682" y="750" textAnchor="middle" fontSize="8.5" fill="#334155">
              Docker / K8s Clusters
            </text>
            <rect x="618" y="762" width="129" height="30" rx="4" fill="#f1f5f9" />
            <text x="682" y="775" textAnchor="middle" fontSize="8" fill="#334155">
              Resource Telemetry
            </text>
            <text x="682" y="786" textAnchor="middle" fontSize="8" fill="#334155">
              Deployment Operations
            </text>
          </g>

          {/* Adapter E: Apps */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("adp_apps")}
            opacity={activeNodesSet.has("adp_apps") ? 1 : 0.2}
          >
            <rect
              x="785"
              y="680"
              width="145"
              height="125"
              rx="10"
              fill="#ffffff"
              stroke={selectedNodeId === "adp_apps" ? "#2563eb" : "#cbd5e1"}
              strokeWidth={selectedNodeId === "adp_apps" ? 2.5 : 1.8}
            />
            <rect x="785" y="680" width="145" height="24" rx="10" fill="#f8fafc" />
            <text x="857" y="696" textAnchor="middle" fontWeight="bold" fontSize="10.5" fill="#1e293b">
              E. Application Access
            </text>
            <rect x="793" y="710" width="129" height="20" rx="4" fill="#f1f5f9" />
            <text x="857" y="724" textAnchor="middle" fontSize="8.5" fill="#334155">
              Local Apps & CLI Tools
            </text>
            <rect x="793" y="736" width="129" height="20" rx="4" fill="#f1f5f9" />
            <text x="857" y="750" textAnchor="middle" fontSize="8.5" fill="#334155">
              REST / GraphQL APIs
            </text>
            <rect x="793" y="762" width="129" height="30" rx="4" fill="#f1f5f9" />
            <text x="857" y="775" textAnchor="middle" fontSize="8" fill="#334155">
              MCP Tool Servers
            </text>
            <text x="857" y="786" textAnchor="middle" fontSize="8" fill="#334155">
              Incoming Webhooks
            </text>
          </g>

          {/* Adapter F: IoT */}
          <g
            className="cursor-pointer"
            onClick={() => setSelectedNodeId("adp_iot")}
            opacity={activeNodesSet.has("adp_iot") ? 1 : 0.2}
          >
            <rect
              x="960"
              y="680"
              width="145"
              height="125"
              rx="10"
              fill="#ffffff"
              stroke={selectedNodeId === "adp_iot" ? "#2563eb" : "#cbd5e1"}
              strokeWidth={selectedNodeId === "adp_iot" ? 2.5 : 1.8}
            />
            <rect x="960" y="680" width="145" height="24" rx="10" fill="#f8fafc" />
            <text x="1032" y="696" textAnchor="middle" fontWeight="bold" fontSize="10.5" fill="#1e293b">
              F. IoT & Smart Home
            </text>
            <rect x="968" y="710" width="129" height="20" rx="4" fill="#f1f5f9" />
            <text x="1032" y="724" textAnchor="middle" fontSize="8.5" fill="#334155">
              MQTT Broker Client
            </text>
            <rect x="968" y="736" width="129" height="20" rx="4" fill="#f1f5f9" />
            <text x="1032" y="750" textAnchor="middle" fontSize="8.5" fill="#334155">
              Home Assistant WS
            </text>
            <rect x="968" y="762" width="129" height="30" rx="4" fill="#f1f5f9" />
            <text x="1032" y="775" textAnchor="middle" fontSize="8" fill="#334155">
              Sensor Telemetry Ingest
            </text>
            <text x="1032" y="786" textAnchor="middle" fontSize="8" fill="#334155">
              Actuator Gated Control
            </text>
          </g>
        </svg>
      </div>

      {/* Node Details Inspector Drawer */}
      <div className="bg-slate-50 border-t border-slate-200 p-5 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div className="flex items-start gap-3.5">
          <div className="w-10 h-10 rounded-xl bg-blue-100 text-blue-700 flex items-center justify-center font-bold text-base border border-blue-200 shrink-0">
            {selectedNode.icon}
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-bold text-slate-900">{selectedNode.title}</h3>
              <span className={`text-[10px] font-mono px-2 py-0.5 rounded-full font-bold ${selectedNode.pillColor}`}>
                {selectedNode.pill}
              </span>
            </div>
            <p className="text-xs text-slate-600 mt-1 max-w-3xl leading-relaxed">
              {selectedNode.desc}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3 text-xs font-mono text-slate-500 shrink-0">
          <span className="bg-white px-3 py-1.5 rounded-lg border border-slate-200">
            Stage: <strong className="text-slate-800">{selectedNode.stage}</strong>
          </span>
          <span className="bg-white px-3 py-1.5 rounded-lg border border-slate-200">
            Risk: <strong className="text-blue-700">{selectedNode.risk}</strong>
          </span>
        </div>
      </div>

      {/* Footer */}
      <div className="bg-white px-6 py-3 border-t border-slate-200 flex flex-wrap items-center justify-between text-xs text-slate-500 gap-3">
        <div className="flex items-center gap-4">
          <span className="flex items-center gap-1.5 font-medium text-slate-700">
            <span className="w-2.5 h-2.5 rounded-full bg-blue-500"></span> Ingress & Security
          </span>
          <span className="flex items-center gap-1.5 font-medium text-slate-700">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500"></span> ULTRON & Kingdom
          </span>
          <span className="flex items-center gap-1.5 font-medium text-slate-700">
            <span className="w-2.5 h-2.5 rounded-full bg-amber-400"></span> Replaceable Models
          </span>
          <span className="flex items-center gap-1.5 font-medium text-slate-700">
            <span className="w-2.5 h-2.5 rounded-full bg-purple-500"></span> 6-Memory Core
          </span>
          <span className="flex items-center gap-1.5 font-medium text-slate-700">
            <span className="w-2.5 h-2.5 rounded-full bg-slate-600"></span> Universal Access
          </span>
        </div>
        <div className="text-[11px] font-mono text-slate-400">
          ULTRON Architectural Specification v10.0
        </div>
      </div>
    </div>
  );
}
