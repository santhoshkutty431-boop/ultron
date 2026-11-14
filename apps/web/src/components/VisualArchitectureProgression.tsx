"use client";

import React, { useState, useEffect } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Play,
  Pause,
  Layers,
  Sparkles,
  Shield,
  Activity,
  Bot,
  Database,
  Cpu,
  Lock,
  ArrowRight,
  RotateCcw,
} from "lucide-react";

import UltronSystemArchitecture from "./UltronSystemArchitecture";

interface StepData {
  step: number;
  title: string;
  desc: string;
  nodes: string[];
  conns?: [string, string][];
}

const REFERENCE_STEPS: StepData[] = [
  {
    step: 1,
    title: "User Interface (Chat)",
    desc: "Initial owner conversational entry point for submitting natural language instructions and receiving streamed responses.",
    nodes: ["node_ui"],
  },
  {
    step: 2,
    title: "Backend API Layer",
    desc: "Core HTTP/WebSocket API routing endpoints receiving payloads from the Chat UI.",
    nodes: ["node_ui", "node_api"],
    conns: [["node_ui", "node_api"]],
  },
  {
    step: 3,
    title: "Coordinator Agent",
    desc: "Central decision head responsible for intent understanding, DAG decomposition, and specialist agent allocation.",
    nodes: ["node_ui", "node_api", "node_group_agents", "node_coord"],
    conns: [
      ["node_ui", "node_api"],
      ["node_api", "node_coord"],
    ],
  },
  {
    step: 4,
    title: "Reasoning Engines (LLMs)",
    desc: "Pluggable model provider layer connecting self-hosted open-weights and third-party frontier LLMs.",
    nodes: ["node_ui", "node_api", "node_group_agents", "node_coord", "node_llms"],
    conns: [
      ["node_ui", "node_api"],
      ["node_api", "node_coord"],
      ["node_coord", "node_llms"],
    ],
  },
  {
    step: 5,
    title: "Domain Specialist Agents",
    desc: "Domain bounded agents: Accounts Agent, Transaction Agent, and Service Agent.",
    nodes: [
      "node_ui",
      "node_api",
      "node_group_agents",
      "node_coord",
      "node_llms",
      "node_accounts_agent",
      "node_tx_agent",
      "node_service_agent",
    ],
    conns: [
      ["node_ui", "node_api"],
      ["node_api", "node_coord"],
      ["node_coord", "node_llms"],
      ["node_coord", "node_accounts_agent"],
      ["node_coord", "node_tx_agent"],
      ["node_coord", "node_service_agent"],
    ],
  },
  {
    step: 6,
    title: "Standardized MCP Tool Servers",
    desc: "Model Context Protocol servers providing scoped, capability-bounded tool access for each specialist.",
    nodes: [
      "node_ui",
      "node_api",
      "node_group_agents",
      "node_coord",
      "node_llms",
      "node_accounts_agent",
      "node_tx_agent",
      "node_service_agent",
      "node_accounts_mcp",
      "node_tx_mcp",
      "node_service_mcp",
    ],
    conns: [
      ["node_ui", "node_api"],
      ["node_api", "node_coord"],
      ["node_coord", "node_llms"],
      ["node_coord", "node_accounts_agent"],
      ["node_coord", "node_tx_agent"],
      ["node_coord", "node_service_agent"],
      ["node_accounts_agent", "node_accounts_mcp"],
      ["node_tx_agent", "node_tx_mcp"],
      ["node_service_agent", "node_service_mcp"],
    ],
  },
  {
    step: 7,
    title: "Domain Tool Handlers",
    desc: "Granular capabilities: Balance Enquiry, Statements, Address Changes, Cheque books, and KYC updates.",
    nodes: [
      "node_ui",
      "node_api",
      "node_group_agents",
      "node_coord",
      "node_llms",
      "node_accounts_agent",
      "node_tx_agent",
      "node_service_agent",
      "node_accounts_mcp",
      "node_tx_mcp",
      "node_service_mcp",
      "node_tools_accounts",
      "node_tools_tx",
      "node_tools_service",
    ],
    conns: [
      ["node_ui", "node_api"],
      ["node_api", "node_coord"],
      ["node_coord", "node_llms"],
      ["node_coord", "node_accounts_agent"],
      ["node_coord", "node_tx_agent"],
      ["node_coord", "node_service_agent"],
      ["node_accounts_agent", "node_accounts_mcp"],
      ["node_tx_agent", "node_tx_mcp"],
      ["node_service_agent", "node_service_mcp"],
      ["node_accounts_mcp", "node_tools_accounts"],
      ["node_tx_mcp", "node_tools_tx"],
      ["node_service_mcp", "node_tools_service"],
    ],
  },
  {
    step: 8,
    title: "Session Store & Shared State",
    desc: "Central persistent store tracking multi-turn conversation history and inter-agent coordination checkpoints.",
    nodes: [
      "node_ui",
      "node_api",
      "node_group_agents",
      "node_coord",
      "node_llms",
      "node_accounts_agent",
      "node_tx_agent",
      "node_service_agent",
      "node_accounts_mcp",
      "node_tx_mcp",
      "node_service_mcp",
      "node_tools_accounts",
      "node_tools_tx",
      "node_tools_service",
      "node_session_store",
    ],
    conns: [
      ["node_ui", "node_api"],
      ["node_api", "node_coord"],
      ["node_coord", "node_llms"],
      ["node_coord", "node_accounts_agent"],
      ["node_coord", "node_tx_agent"],
      ["node_coord", "node_service_agent"],
      ["node_accounts_agent", "node_accounts_mcp"],
      ["node_tx_agent", "node_tx_mcp"],
      ["node_service_agent", "node_service_mcp"],
      ["node_accounts_mcp", "node_tools_accounts"],
      ["node_tx_mcp", "node_tools_tx"],
      ["node_service_mcp", "node_tools_service"],
      ["node_group_agents", "node_session_store"],
    ],
  },
  {
    step: 9,
    title: "Dual Observability Telemetry",
    desc: "Prompts, agent turns, and tool call traces paired with hardware telemetry (CPU, RAM, Disk).",
    nodes: [
      "node_ui",
      "node_api",
      "node_group_agents",
      "node_coord",
      "node_llms",
      "node_accounts_agent",
      "node_tx_agent",
      "node_service_agent",
      "node_accounts_mcp",
      "node_tx_mcp",
      "node_service_mcp",
      "node_tools_accounts",
      "node_tools_tx",
      "node_tools_service",
      "node_session_store",
      "node_observability",
    ],
    conns: [
      ["node_ui", "node_api"],
      ["node_api", "node_coord"],
      ["node_coord", "node_llms"],
      ["node_coord", "node_accounts_agent"],
      ["node_coord", "node_tx_agent"],
      ["node_coord", "node_service_agent"],
      ["node_accounts_agent", "node_accounts_mcp"],
      ["node_tx_agent", "node_tx_mcp"],
      ["node_service_agent", "node_service_mcp"],
      ["node_accounts_mcp", "node_tools_accounts"],
      ["node_tx_mcp", "node_tools_tx"],
      ["node_service_mcp", "node_tools_service"],
      ["node_group_agents", "node_session_store"],
      ["node_group_agents", "node_observability"],
    ],
  },
  {
    step: 10,
    title: "Cost Tracker",
    desc: "Real-time token velocity accounting and strict financial budget ceiling enforcement.",
    nodes: [
      "node_ui",
      "node_api",
      "node_group_agents",
      "node_coord",
      "node_llms",
      "node_accounts_agent",
      "node_tx_agent",
      "node_service_agent",
      "node_accounts_mcp",
      "node_tx_mcp",
      "node_service_mcp",
      "node_tools_accounts",
      "node_tools_tx",
      "node_tools_service",
      "node_session_store",
      "node_observability",
      "node_cost_tracker",
    ],
    conns: [
      ["node_ui", "node_api"],
      ["node_api", "node_coord"],
      ["node_coord", "node_llms"],
      ["node_coord", "node_accounts_agent"],
      ["node_coord", "node_tx_agent"],
      ["node_coord", "node_service_agent"],
      ["node_accounts_agent", "node_accounts_mcp"],
      ["node_tx_agent", "node_tx_mcp"],
      ["node_service_agent", "node_service_mcp"],
      ["node_accounts_mcp", "node_tools_accounts"],
      ["node_tx_mcp", "node_tools_tx"],
      ["node_service_mcp", "node_tools_service"],
      ["node_group_agents", "node_session_store"],
      ["node_group_agents", "node_observability"],
      ["node_observability", "node_cost_tracker"],
    ],
  },
  {
    step: 11,
    title: "Agent Evaluation Suite",
    desc: "Reproducible evaluation benchmarks across 18 dimensions, release gates, and regression detectors.",
    nodes: [
      "node_ui",
      "node_api",
      "node_group_agents",
      "node_coord",
      "node_llms",
      "node_accounts_agent",
      "node_tx_agent",
      "node_service_agent",
      "node_accounts_mcp",
      "node_tx_mcp",
      "node_service_mcp",
      "node_tools_accounts",
      "node_tools_tx",
      "node_tools_service",
      "node_session_store",
      "node_observability",
      "node_cost_tracker",
      "node_eval_suite",
    ],
    conns: [
      ["node_ui", "node_api"],
      ["node_api", "node_coord"],
      ["node_coord", "node_llms"],
      ["node_coord", "node_accounts_agent"],
      ["node_coord", "node_tx_agent"],
      ["node_coord", "node_service_agent"],
      ["node_accounts_agent", "node_accounts_mcp"],
      ["node_tx_agent", "node_tx_mcp"],
      ["node_service_agent", "node_service_mcp"],
      ["node_accounts_mcp", "node_tools_accounts"],
      ["node_tx_mcp", "node_tools_tx"],
      ["node_service_mcp", "node_tools_service"],
      ["node_group_agents", "node_session_store"],
      ["node_group_agents", "node_observability"],
      ["node_observability", "node_cost_tracker"],
      ["node_group_agents", "node_eval_suite"],
    ],
  },
  {
    step: 12,
    title: "PII Redaction",
    desc: "Zero-leakage secret masking and automated PII scrubbing before prompts reach the LLM layer.",
    nodes: [
      "node_ui",
      "node_api",
      "node_group_agents",
      "node_coord",
      "node_llms",
      "node_accounts_agent",
      "node_tx_agent",
      "node_service_agent",
      "node_accounts_mcp",
      "node_tx_mcp",
      "node_service_mcp",
      "node_tools_accounts",
      "node_tools_tx",
      "node_tools_service",
      "node_session_store",
      "node_observability",
      "node_cost_tracker",
      "node_eval_suite",
      "node_pii_redaction",
    ],
    conns: [
      ["node_ui", "node_api"],
      ["node_api", "node_coord"],
      ["node_coord", "node_llms"],
      ["node_coord", "node_accounts_agent"],
      ["node_coord", "node_tx_agent"],
      ["node_coord", "node_service_agent"],
      ["node_accounts_agent", "node_accounts_mcp"],
      ["node_tx_agent", "node_tx_mcp"],
      ["node_service_agent", "node_service_mcp"],
      ["node_accounts_mcp", "node_tools_accounts"],
      ["node_tx_mcp", "node_tools_tx"],
      ["node_service_mcp", "node_tools_service"],
      ["node_group_agents", "node_session_store"],
      ["node_group_agents", "node_observability"],
      ["node_observability", "node_cost_tracker"],
      ["node_group_agents", "node_eval_suite"],
      ["node_group_agents", "node_pii_redaction"],
    ],
  },
  {
    step: 13,
    title: "Authorisation & Bank Identity",
    desc: "Cryptographic token verification, role-based tool authorization, and identity provider integration.",
    nodes: [
      "node_ui",
      "node_api",
      "node_group_agents",
      "node_coord",
      "node_llms",
      "node_accounts_agent",
      "node_tx_agent",
      "node_service_agent",
      "node_accounts_mcp",
      "node_tx_mcp",
      "node_service_mcp",
      "node_tools_accounts",
      "node_tools_tx",
      "node_tools_service",
      "node_session_store",
      "node_observability",
      "node_cost_tracker",
      "node_eval_suite",
      "node_pii_redaction",
      "node_auth_provider",
      "node_authorisation",
    ],
    conns: [
      ["node_ui", "node_api"],
      ["node_api", "node_coord"],
      ["node_coord", "node_authorisation"],
      ["node_coord", "node_llms"],
      ["node_coord", "node_accounts_agent"],
      ["node_coord", "node_tx_agent"],
      ["node_coord", "node_service_agent"],
      ["node_accounts_agent", "node_accounts_mcp"],
      ["node_tx_agent", "node_tx_mcp"],
      ["node_service_agent", "node_service_mcp"],
      ["node_accounts_mcp", "node_tools_accounts"],
      ["node_tx_mcp", "node_tools_tx"],
      ["node_service_mcp", "node_tools_service"],
      ["node_group_agents", "node_session_store"],
      ["node_group_agents", "node_observability"],
      ["node_observability", "node_cost_tracker"],
      ["node_group_agents", "node_eval_suite"],
      ["node_group_agents", "node_pii_redaction"],
    ],
  },
  {
    step: 14,
    title: "Edge Layer Security (Complete Architecture)",
    desc: "Web Application Firewall (WAF), DDoS mitigation, Rate Limiting, and secure API Gateway protecting the core intelligence system.",
    nodes: [
      "node_ui",
      "node_edge_layer",
      "node_api",
      "node_group_agents",
      "node_coord",
      "node_llms",
      "node_accounts_agent",
      "node_tx_agent",
      "node_service_agent",
      "node_accounts_mcp",
      "node_tx_mcp",
      "node_service_mcp",
      "node_tools_accounts",
      "node_tools_tx",
      "node_tools_service",
      "node_session_store",
      "node_observability",
      "node_cost_tracker",
      "node_eval_suite",
      "node_pii_redaction",
      "node_auth_provider",
      "node_authorisation",
    ],
    conns: [
      ["node_ui", "node_edge_layer"],
      ["node_edge_layer", "node_auth_provider"],
      ["node_edge_layer", "node_api"],
      ["node_api", "node_coord"],
      ["node_coord", "node_authorisation"],
      ["node_coord", "node_accounts_agent"],
      ["node_coord", "node_tx_agent"],
      ["node_coord", "node_service_agent"],
      ["node_group_agents", "node_observability"],
      ["node_group_agents", "node_pii_redaction"],
      ["node_pii_redaction", "node_eval_suite"],
      ["node_eval_suite", "node_llms"],
      ["node_group_agents", "node_llms"],
      ["node_group_agents", "node_session_store"],
      ["node_observability", "node_cost_tracker"],
      ["node_accounts_agent", "node_accounts_mcp"],
      ["node_tx_agent", "node_tx_mcp"],
      ["node_service_agent", "node_service_mcp"],
      ["node_accounts_mcp", "node_tools_accounts"],
      ["node_tx_mcp", "node_tools_tx"],
      ["node_service_mcp", "node_tools_service"],
    ],
  },
];

export default function VisualArchitectureProgression() {
  const [displayMode, setDisplayMode] = useState<"ultron" | "reference">("ultron");
  const [currentStepIndex, setCurrentStepIndex] = useState(13); // default to Step 14
  const [isPlaying, setIsPlaying] = useState(false);

  useEffect(() => {
    let timer: any = null;
    if (isPlaying) {
      timer = setInterval(() => {
        setCurrentStepIndex((prev) => (prev < REFERENCE_STEPS.length - 1 ? prev + 1 : 0));
      }, 2500);
    }
    return () => clearInterval(timer);
  }, [isPlaying]);

  const stepData = REFERENCE_STEPS[currentStepIndex];
  const activeNodes = new Set(stepData.nodes);
  const activeConns = stepData.conns || [];

  return (
    <div className="flex flex-col gap-3">
      {/* View Selector Ribbon */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between bg-slate-900 text-white px-5 py-3 rounded-2xl shadow-lg border border-slate-800 gap-3">
        <div className="flex items-center gap-3">
          <span className="text-xs font-mono font-bold tracking-wider text-slate-400 uppercase">
            Select Visual Diagram:
          </span>
          <div className="flex items-center bg-slate-800 p-1 rounded-xl border border-slate-700 text-xs font-semibold">
            <button
              onClick={() => setDisplayMode("ultron")}
              className={`px-3.5 py-1.5 rounded-lg transition ${
                displayMode === "ultron"
                  ? "bg-blue-600 text-white shadow"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              ULTRON Project Architecture (Stages 1–10)
            </button>
            <button
              onClick={() => setDisplayMode("reference")}
              className={`px-3.5 py-1.5 rounded-lg transition ${
                displayMode === "reference"
                  ? "bg-blue-600 text-white shadow"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              Reference Progression (14 Steps)
            </button>
          </div>
        </div>
        <div className="text-xs text-slate-400 font-mono">
          {displayMode === "ultron" ? "Native ULTRON Super Agent System" : "Reference Bank Architecture Blueprint"}
        </div>
      </div>

      {displayMode === "ultron" ? (
        <UltronSystemArchitecture />
      ) : (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-xl overflow-hidden flex flex-col">
          {/* Top Step Header matching user's exact screenshot format */}
      <div className="bg-slate-50/90 border-b border-slate-200 px-6 py-4 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h2 className="text-base font-bold text-slate-900 tracking-tight flex items-center gap-2">
              Step {stepData.step}: {stepData.title}
            </h2>
            <span className="text-xs bg-blue-100 text-blue-700 font-semibold px-2.5 py-0.5 rounded-full border border-blue-200">
              Interactive Canvas
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">{stepData.desc}</p>
        </div>

        {/* Stepper Controls */}
        <div className="flex items-center gap-2">
          <div className="flex items-center bg-white border border-slate-200 rounded-xl shadow-sm p-1">
            <button
              onClick={() => setCurrentStepIndex((prev) => (prev > 0 ? prev - 1 : REFERENCE_STEPS.length - 1))}
              className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-600 transition"
              title="Previous Step"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="px-3 text-xs font-bold font-mono text-slate-700">
              {stepData.step} / {REFERENCE_STEPS.length}
            </span>
            <button
              onClick={() => setCurrentStepIndex((prev) => (prev < REFERENCE_STEPS.length - 1 ? prev + 1 : 0))}
              className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-600 transition"
              title="Next Step"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>

          <button
            onClick={() => setIsPlaying(!isPlaying)}
            className={`flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold shadow-sm transition ${
              isPlaying ? "bg-amber-500 text-white hover:bg-amber-600" : "bg-blue-600 text-white hover:bg-blue-700"
            }`}
          >
            {isPlaying ? (
              <>
                <Pause className="w-3.5 h-3.5 fill-white" /> Pause
              </>
            ) : (
              <>
                <Play className="w-3.5 h-3.5 fill-white" /> Auto Play
              </>
            )}
          </button>
        </div>
      </div>

      {/* Step Pills Bar */}
      <div className="bg-white border-b border-slate-100 px-6 py-2 flex items-center gap-1.5 overflow-x-auto text-[11px] font-mono scrollbar-none">
        <span className="text-slate-400 font-sans text-[10px] font-bold mr-2 uppercase tracking-wider">Timeline:</span>
        {REFERENCE_STEPS.map((s, idx) => (
          <button
            key={s.step}
            onClick={() => setCurrentStepIndex(idx)}
            className={`px-2 py-0.5 rounded transition ${
              idx === currentStepIndex
                ? "bg-blue-600 text-white font-bold shadow-sm"
                : idx < currentStepIndex
                ? "bg-blue-100 text-blue-700 hover:bg-blue-200"
                : "bg-slate-100 text-slate-400 hover:bg-slate-200"
            }`}
          >
            Step {s.step}
          </button>
        ))}
      </div>

      {/* SVG Canvas with Technical Grid Paper Background */}
      <div
        className="relative w-full overflow-x-auto p-8 flex items-center justify-center min-h-[720px] select-none"
        style={{
          backgroundColor: "#fcfdfe",
          backgroundImage:
            "linear-gradient(to right, #edf2f7 1px, transparent 1px), linear-gradient(to bottom, #edf2f7 1px, transparent 1px)",
          backgroundSize: "20px 20px",
        }}
      >
        <svg width="1080" height="640" viewBox="0 0 1080 640" className="overflow-visible text-xs">
          <defs>
            <marker id="arr-blue" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#60a5fa" />
            </marker>
          </defs>

          {/* Dotted Agent Group Container */}
          {activeNodes.has("node_group_agents") && (
            <rect
              x="300"
              y="245"
              width="460"
              height="180"
              rx="12"
              fill="rgba(240, 249, 255, 0.45)"
              stroke="#38bdf8"
              strokeWidth="1.5"
              strokeDasharray="5 5"
            />
          )}

          {/* Connectors */}
          {activeConns.map(([fromId, toId], idx) => {
            let path = "";
            if (fromId === "node_ui" && toId === "node_edge_layer") path = "M 530 68 L 530 95";
            else if (fromId === "node_ui" && toId === "node_api") path = "M 530 68 L 530 180";
            else if (fromId === "node_edge_layer" && toId === "node_auth_provider") path = "M 640 122 L 730 122";
            else if (fromId === "node_edge_layer" && toId === "node_api") path = "M 530 150 L 530 180";
            else if (fromId === "node_api" && toId === "node_coord") path = "M 530 224 L 530 260";
            else if (fromId === "node_coord" && toId === "node_authorisation") path = "M 460 284 L 270 312";
            else if (fromId === "node_coord" && toId === "node_accounts_agent") path = "M 490 308 L 490 325 L 375 325 L 375 345";
            else if (fromId === "node_coord" && toId === "node_tx_agent") path = "M 530 308 L 530 345";
            else if (fromId === "node_coord" && toId === "node_service_agent") path = "M 570 308 L 570 325 L 682 325 L 682 345";
            else if (fromId === "node_accounts_agent" && toId === "node_accounts_mcp") path = "M 375 395 L 375 445";
            else if (fromId === "node_tx_agent" && toId === "node_tx_mcp") path = "M 530 395 L 530 445";
            else if (fromId === "node_service_agent" && toId === "node_service_mcp") path = "M 682 395 L 682 445";
            else if (fromId === "node_accounts_mcp" && toId === "node_tools_accounts") path = "M 375 487 L 375 505 L 330 505 L 330 525";
            else if (fromId === "node_tx_mcp" && toId === "node_tools_tx") path = "M 530 487 L 530 525";
            else if (fromId === "node_service_mcp" && toId === "node_tools_service") path = "M 682 487 L 682 505 L 825 505 L 825 525";
            else if (fromId === "node_group_agents" && toId === "node_observability") path = "M 300 415 L 280 415";
            else if (fromId === "node_observability" && toId === "node_cost_tracker") path = "M 170 450 L 170 485";
            else if (fromId === "node_group_agents" && toId === "node_pii_redaction") path = "M 605 245 L 605 227 L 770 227";
            else if (fromId === "node_pii_redaction" && toId === "node_eval_suite") path = "M 825 249 L 825 275";
            else if (fromId === "node_eval_suite" && toId === "node_llms") path = "M 827 323 L 827 355";
            else if (fromId === "node_group_agents" && toId === "node_eval_suite") path = "M 760 300 L 770 300";
            else if (fromId === "node_group_agents" && toId === "node_llms") path = "M 760 385 L 770 385";
            else if (fromId === "node_group_agents" && toId === "node_session_store") path = "M 760 415 L 800 470";

            return path ? (
              <path key={idx} d={path} fill="none" stroke="#60a5fa" strokeWidth="1.8" markerEnd="url(#arr-blue)" />
            ) : null;
          })}

          {/* 1. User Interface (Chat) */}
          {activeNodes.has("node_ui") && (
            <g>
              <rect x="460" y="20" width="140" height="48" rx="8" fill="#dbeafe" stroke="#93c5fd" strokeWidth="1.5" />
              <text x="530" y="42" fill="#1e3a8a" textAnchor="middle" fontWeight="bold" fontSize="11">User Interface</text>
              <text x="530" y="56" fill="#1e40af" textAnchor="middle" fontSize="10">(chat)</text>
            </g>
          )}

          {/* 2. Edge Layer Security */}
          {activeNodes.has("node_edge_layer") && (
            <g className="filter drop-shadow-md">
              <rect x="420" y="95" width="220" height="55" rx="8" fill="#bfdbfe" stroke="#60a5fa" strokeWidth="2" />
              <text x="530" y="118" fill="#1e3a8a" textAnchor="middle" fontWeight="bold" fontSize="11.5">Edge Layer</text>
              <text x="530" y="134" fill="#1e40af" textAnchor="middle" fontSize="9.5">(WAF, DDoS, Rate Limits, API Gateway)</text>
            </g>
          )}

          {/* 3. Authentication Bank Provider */}
          {activeNodes.has("node_auth_provider") && (
            <g>
              <rect x="730" y="95" width="180" height="55" rx="8" fill="#dbeafe" stroke="#93c5fd" strokeWidth="1.5" />
              <text x="820" y="118" fill="#1e3a8a" textAnchor="middle" fontWeight="bold" fontSize="11">Authentication</text>
              <text x="820" y="134" fill="#1e40af" textAnchor="middle" fontSize="9.5">Bank's identity provider</text>
            </g>
          )}

          {/* 4. API */}
          {activeNodes.has("node_api") && (
            <g>
              <rect x="475" y="180" width="110" height="44" rx="8" fill="#dbeafe" stroke="#93c5fd" strokeWidth="1.5" />
              <text x="530" y="207" fill="#1e3a8a" textAnchor="middle" fontWeight="bold" fontSize="13">API</text>
            </g>
          )}

          {/* 5. Coordinator Agent */}
          {activeNodes.has("node_coord") && (
            <g>
              <rect x="460" y="260" width="140" height="48" rx="8" fill="#dcfce7" stroke="#86efac" strokeWidth="2" />
              <text x="530" y="282" fill="#14532d" textAnchor="middle" fontWeight="bold" fontSize="11">Coordinator</text>
              <text x="530" y="296" fill="#15803d" textAnchor="middle" fontSize="11">Agent</text>
            </g>
          )}

          {/* 6. Sub-Agents */}
          {activeNodes.has("node_accounts_agent") && (
            <g>
              <rect x="320" y="345" width="110" height="50" rx="8" fill="#dcfce7" stroke="#86efac" strokeWidth="1.5" />
              <text x="375" y="367" fill="#14532d" textAnchor="middle" fontWeight="bold" fontSize="11">Accounts</text>
              <text x="375" y="381" fill="#15803d" textAnchor="middle" fontSize="11">Agent</text>
            </g>
          )}
          {activeNodes.has("node_tx_agent") && (
            <g>
              <rect x="470" y="345" width="120" height="50" rx="8" fill="#dcfce7" stroke="#86efac" strokeWidth="1.5" />
              <text x="530" y="367" fill="#14532d" textAnchor="middle" fontWeight="bold" fontSize="11">Transaction</text>
              <text x="530" y="381" fill="#15803d" textAnchor="middle" fontSize="11">Agent</text>
            </g>
          )}
          {activeNodes.has("node_service_agent") && (
            <g>
              <rect x="625" y="345" width="115" height="50" rx="8" fill="#dcfce7" stroke="#86efac" strokeWidth="1.5" />
              <text x="682" y="367" fill="#14532d" textAnchor="middle" fontWeight="bold" fontSize="11">Service</text>
              <text x="682" y="381" fill="#15803d" textAnchor="middle" fontSize="11">Agent</text>
            </g>
          )}

          {/* 7. Authorisation (Left) */}
          {activeNodes.has("node_authorisation") && (
            <g>
              <rect x="160" y="290" width="110" height="44" rx="8" fill="#dbeafe" stroke="#93c5fd" strokeWidth="1.5" />
              <text x="215" y="317" fill="#1e3a8a" textAnchor="middle" fontWeight="bold" fontSize="11">Authorisation</text>
            </g>
          )}

          {/* 8. Observability Block */}
          {activeNodes.has("node_observability") && (
            <g>
              <rect x="80" y="375" width="200" height="75" rx="8" fill="#ffffff" stroke="#94a3b8" strokeWidth="1.5" />
              <rect x="80" y="375" width="200" height="20" rx="8" fill="#f1f5f9" />
              <text x="180" y="389" textAnchor="middle" fontWeight="bold" fontSize="10" fill="#1e293b">Observability</text>
              <rect x="83" y="398" width="95" height="48" rx="4" fill="#dcfce7" stroke="#bbf7d0" />
              <text x="130" y="417" textAnchor="middle" fontSize="8.5" fill="#15803d">Prompts, Agent</text>
              <text x="130" y="429" textAnchor="middle" fontSize="8.5" fill="#15803d">calls, Tool Calls</text>
              <text x="130" y="439" textAnchor="middle" fontSize="8.5" fill="#15803d">etc.</text>
              <rect x="182" y="398" width="95" height="48" rx="4" fill="#dbeafe" stroke="#bfdbfe" />
              <text x="230" y="419" textAnchor="middle" fontSize="8.5" fill="#1e40af">CPU, Memory,</text>
              <text x="230" y="431" textAnchor="middle" fontSize="8.5" fill="#1e40af">Disk utilisation</text>
              <text x="230" y="441" textAnchor="middle" fontSize="8.5" fill="#1e40af">etc.</text>
            </g>
          )}

          {/* 9. Cost Tracker */}
          {activeNodes.has("node_cost_tracker") && (
            <g>
              <rect x="110" y="485" width="120" height="46" rx="8" fill="#dcfce7" stroke="#86efac" strokeWidth="1.5" />
              <text x="170" y="512" fill="#14532d" textAnchor="middle" fontWeight="bold" fontSize="11">Cost Tracker</text>
            </g>
          )}

          {/* 10. PII Redaction */}
          {activeNodes.has("node_pii_redaction") && (
            <g>
              <rect x="770" y="205" width="110" height="44" rx="8" fill="#dbeafe" stroke="#93c5fd" strokeWidth="1.5" />
              <text x="825" y="225" fill="#1e3a8a" textAnchor="middle" fontWeight="bold" fontSize="11">PII</text>
              <text x="825" y="239" fill="#1e40af" textAnchor="middle" fontSize="11">Redaction</text>
            </g>
          )}

          {/* 11. Agent Evaluation Suite */}
          {activeNodes.has("node_eval_suite") && (
            <g>
              <rect x="770" y="275" width="115" height="48" rx="8" fill="#dcfce7" stroke="#86efac" strokeWidth="1.5" />
              <text x="827" y="295" fill="#14532d" textAnchor="middle" fontWeight="bold" fontSize="10.5">Agent</text>
              <text x="827" y="307" fill="#15803d" textAnchor="middle" fontSize="9.5">Evaluation Suite</text>
            </g>
          )}

          {/* 12. Reasoning Engines (LLM) */}
          {activeNodes.has("node_llms") && (
            <g>
              <rect x="770" y="355" width="260" height="60" rx="8" fill="#fef9c3" stroke="#fde047" strokeWidth="1.5" strokeDasharray="4 4" />
              <rect x="780" y="365" width="115" height="40" rx="6" fill="#fef08a" stroke="#facc15" strokeWidth="1" />
              <text x="837" y="390" textAnchor="middle" fontSize="10.5" fontWeight="bold" fill="#854d0e">Self Hosted LLM</text>
              <rect x="905" y="365" width="115" height="40" rx="6" fill="#fef08a" stroke="#facc15" strokeWidth="1" />
              <text x="962" y="390" textAnchor="middle" fontSize="10.5" fontWeight="bold" fill="#854d0e">Third-party LLM</text>
            </g>
          )}

          {/* 13. Session Store Cylinder */}
          {activeNodes.has("node_session_store") && (
            <g>
              <rect x="800" y="455" width="130" height="50" rx="12" fill="#dbeafe" stroke="#93c5fd" strokeWidth="1.5" />
              <text x="865" y="485" textAnchor="middle" fontWeight="bold" fontSize="11" fill="#1e40af">Session Store</text>
              <text x="945" y="475" fontSize="9.5" fill="#475569">Conversation History</text>
              <text x="945" y="493" fontSize="9.5" fill="#475569">Inter-agent shared state</text>
            </g>
          )}

          {/* 14. MCP Servers */}
          {activeNodes.has("node_accounts_mcp") && (
            <g>
              <rect x="320" y="445" width="110" height="42" rx="6" fill="#dcfce7" stroke="#86efac" strokeWidth="1.5" />
              <text x="375" y="463" fill="#14532d" textAnchor="middle" fontWeight="bold" fontSize="10">Accounts MCP</text>
              <text x="375" y="475" fill="#15803d" textAnchor="middle" fontSize="9">Server</text>
            </g>
          )}
          {activeNodes.has("node_tx_mcp") && (
            <g>
              <rect x="475" y="445" width="110" height="42" rx="6" fill="#dcfce7" stroke="#86efac" strokeWidth="1.5" />
              <text x="530" y="463" fill="#14532d" textAnchor="middle" fontWeight="bold" fontSize="10">Transactions</text>
              <text x="530" y="475" fill="#15803d" textAnchor="middle" fontSize="9">MCP Server</text>
            </g>
          )}
          {activeNodes.has("node_service_mcp") && (
            <g>
              <rect x="630" y="445" width="110" height="42" rx="6" fill="#dcfce7" stroke="#86efac" strokeWidth="1.5" />
              <text x="685" y="463" fill="#14532d" textAnchor="middle" fontWeight="bold" fontSize="10">Service MCP</text>
              <text x="685" y="475" fill="#15803d" textAnchor="middle" fontSize="9">Server</text>
            </g>
          )}

          {/* 15. Gray Tools Bottom Container */}
          {activeNodes.has("node_tools_accounts") && (
            <g>
              <rect x="255" y="525" width="150" height="55" rx="6" fill="#f1f5f9" stroke="#cbd5e1" strokeWidth="1" />
              <rect x="265" y="535" width="130" height="35" rx="4" fill="#ffffff" stroke="#94a3b8" strokeWidth="1" />
              <text x="330" y="557" textAnchor="middle" fontSize="10" fill="#334155">Balance Enquiry</text>
            </g>
          )}
          {activeNodes.has("node_tools_tx") && (
            <g>
              <rect x="420" y="525" width="220" height="55" rx="6" fill="#f1f5f9" stroke="#cbd5e1" strokeWidth="1" />
              <rect x="430" y="535" width="95" height="35" rx="4" fill="#ffffff" stroke="#94a3b8" strokeWidth="1" />
              <text x="477" y="552" textAnchor="middle" fontSize="9" fill="#334155">Transaction Details</text>
              <rect x="535" y="535" width="95" height="35" rx="4" fill="#ffffff" stroke="#94a3b8" strokeWidth="1" />
              <text x="582" y="552" textAnchor="middle" fontSize="9" fill="#334155">Statement Request</text>
            </g>
          )}
          {activeNodes.has("node_tools_service") && (
            <g>
              <rect x="655" y="525" width="340" height="55" rx="6" fill="#f1f5f9" stroke="#cbd5e1" strokeWidth="1" />
              <rect x="665" y="535" width="95" height="35" rx="4" fill="#ffffff" stroke="#94a3b8" strokeWidth="1" />
              <text x="712" y="552" textAnchor="middle" fontSize="9" fill="#334155">Change of Address</text>
              <rect x="770" y="535" width="95" height="35" rx="4" fill="#ffffff" stroke="#94a3b8" strokeWidth="1" />
              <text x="817" y="552" textAnchor="middle" fontSize="9" fill="#334155">Cheque book req</text>
              <rect x="875" y="535" width="105" height="35" rx="4" fill="#ffffff" stroke="#94a3b8" strokeWidth="1" />
              <text x="927" y="557" textAnchor="middle" fontSize="9.5" fill="#334155">KYC update</text>
            </g>
          )}
        </svg>
      </div>

      {/* Footer Details */}
      <div className="bg-slate-50 px-6 py-3 border-t border-slate-200 flex flex-wrap items-center justify-between text-xs text-slate-500 gap-3">
        <div className="flex items-center gap-4">
          <span className="flex items-center gap-1.5 font-medium text-slate-700">
            <span className="w-2.5 h-2.5 rounded-full bg-blue-500"></span> Client & Security
          </span>
          <span className="flex items-center gap-1.5 font-medium text-slate-700">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500"></span> Agents & MCP Tools
          </span>
          <span className="flex items-center gap-1.5 font-medium text-slate-700">
            <span className="w-2.5 h-2.5 rounded-full bg-amber-400"></span> Reasoning Models
          </span>
        </div>
        <div className="text-[11px] font-mono text-slate-400">
          ULTRON Architecture Standard • Step {stepData.step} of 14 Active
        </div>
      </div>
        </div>
      )}
    </div>
  );
}
