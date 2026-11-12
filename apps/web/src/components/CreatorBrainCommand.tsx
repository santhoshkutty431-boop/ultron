"use client";

import React, { useState } from "react";
import { Send, Sparkles, AlertTriangle, CheckCircle2, ArrowRight, ShieldAlert, Cpu } from "lucide-react";
import type { CreatorCommandResponse, PlanStep } from "@creator-os/shared-types";

interface CreatorBrainCommandProps {
  onPlanCreated?: (response: CreatorCommandResponse) => void;
}

const EXAMPLE_PROMPTS = [
  {
    label: "Continue",
    text: "Continue Episode 08",
  },
  {
    label: "Daily",
    text: "Prepare today's content",
  },
  {
    label: "Pending",
    text: "Show my pending Reels",
  },
  {
    label: "Audience",
    text: "Show the comments that need my attention",
  },
  {
    label: "Analytics",
    text: "Analyse the performance of my last 10 Reels",
  },
  {
    label: "Tamil",
    text: "ஒரு 45 வினாடி நகைச்சுவை வீடியோ உருவாக்கு ரோபோ பற்றி",
  },
  {
    label: "Tanglish",
    text: "Oru 30s funny robot short create pannu Tamil-English mixed",
  },
];

export default function CreatorBrainCommand({ onPlanCreated }: CreatorBrainCommandProps) {
  const [prompt, setPrompt] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<CreatorCommandResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prompt.trim() || loading) return;

    setLoading(true);
    setError(null);

    try {
      // In development session, fallback to direct fetch or proxy
      const res = await fetch("/api/v1/brain/command", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass", // In dev mode
        },
        body: JSON.stringify({ prompt: prompt.trim() }),
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Server responded with ${res.status}`);
      }

      const data: CreatorCommandResponse = await res.json();
      setResult(data);
      if (onPlanCreated) onPlanCreated(data);
    } catch (err: any) {
      setError(err.message || "Failed to submit command to Creator Brain Core.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-surface-850 rounded-xl border border-surface-800 p-6 shadow-xl">
      {/* Brain Header */}
      <div className="flex items-center justify-between pb-4 border-b border-surface-800">
        <div className="flex items-center gap-2">
          <div className="p-2 rounded-lg bg-brand-600/20 text-brand-500 border border-brand-500/30">
            <Cpu className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-white">Creator Brain Command Center</h2>
            <p className="text-xs text-gray-400">
              Direct natural language Handler for Tamil, English, & Tanglish production workflows
            </p>
          </div>
        </div>
        <span className="text-[11px] font-mono px-2.5 py-1 rounded bg-surface-800 text-gray-300 border border-surface-700">
          HANDLER: CREATOR BRAIN CORE v0.1
        </span>
      </div>

      {/* Input Form */}
      <form onSubmit={handleSubmit} className="mt-4">
        <div className="relative">
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Type your creative request (e.g. தமிழ்: ஒரு 45s நகைச்சுவை வீடியோ உருவாக்கு... or Tanglish: Oru 30s robot story create pannu...)"
            rows={3}
            className="w-full bg-surface-900 border border-surface-700 rounded-lg p-3 text-sm text-gray-100 placeholder-gray-500 focus:outline-none focus:border-brand-500 transition resize-none"
          />
          <button
            type="submit"
            disabled={loading || !prompt.trim()}
            className="absolute right-3 bottom-3 px-4 py-2 bg-brand-600 hover:bg-brand-500 disabled:opacity-40 disabled:cursor-not-allowed text-white text-xs font-semibold rounded-lg flex items-center gap-1.5 transition shadow-lg shadow-brand-600/30"
          >
            {loading ? (
              <span className="animate-spin w-4 h-4 border-2 border-white border-t-transparent rounded-full" />
            ) : (
              <>
                <span>Parse & Plan</span>
                <Send className="w-3.5 h-3.5" />
              </>
            )}
          </button>
        </div>

        {/* Example Prompt Chips */}
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="text-[11px] text-gray-500 font-medium">Examples:</span>
          {EXAMPLE_PROMPTS.map((ex, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => setPrompt(ex.text)}
              className="text-[11px] bg-surface-800 hover:bg-surface-700 text-gray-300 px-2.5 py-1 rounded-md border border-surface-700/60 transition"
            >
              <span className="font-semibold text-brand-400 mr-1">[{ex.label}]</span>
              {ex.text.length > 35 ? ex.text.substring(0, 35) + "..." : ex.text}
            </button>
          ))}
        </div>
      </form>

      {/* Error Banner */}
      {error && (
        <div className="mt-4 p-4 rounded-lg bg-red-950/40 border border-red-800/60 flex items-start gap-3">
          <AlertTriangle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
          <div className="text-xs text-red-200">
            <p className="font-bold">Execution Error</p>
            <p className="mt-0.5 text-red-300">{error}</p>
          </div>
        </div>
      )}

      {/* Parsed Result & DAG Plan Display */}
      {result && (
        <div className="mt-6 pt-5 border-t border-surface-800 space-y-4">
          {/* Truthful Provider Status Banner */}
          {!result.is_configured ? (
            <div className="p-4 rounded-lg bg-amber-950/40 border border-amber-800/60 flex items-start gap-3">
              <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
              <div className="text-xs text-amber-200">
                <p className="font-bold text-amber-300">Truthful Provider State: Model Unconfigured</p>
                <p className="mt-1 text-amber-200/90 leading-relaxed">{result.message}</p>
                {result.missing_configurations.length > 0 && (
                  <div className="mt-2 flex items-center gap-2 font-mono text-[11px] text-amber-400 bg-amber-950/60 px-2.5 py-1 rounded border border-amber-800/40">
                    <span>Missing:</span>
                    <span>{result.missing_configurations.join(", ")}</span>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="p-3 rounded-lg bg-emerald-950/40 border border-emerald-800/60 flex items-center gap-2 text-xs text-emerald-300">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
              <span>{result.message}</span>
            </div>
          )}

          {/* Validated Intent Summary */}
          <div className="bg-surface-900 rounded-lg p-4 border border-surface-800">
            <h3 className="text-xs font-bold text-gray-300 uppercase tracking-wider mb-2">
              Parsed Intent Metadata
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div>
                <span className="text-gray-500 block text-[10px] uppercase">Category</span>
                <span className="font-semibold text-gray-200">{result.intent.category}</span>
              </div>
              <div>
                <span className="text-gray-500 block text-[10px] uppercase">Detected Language</span>
                <span className="font-semibold text-brand-400 uppercase">
                  {result.intent.detected_language}
                </span>
              </div>
              <div>
                <span className="text-gray-500 block text-[10px] uppercase">Target Duration</span>
                <span className="font-semibold text-gray-200">
                  {result.intent.target_duration_seconds} seconds
                </span>
              </div>
              <div>
                <span className="text-gray-500 block text-[10px] uppercase">Confidence</span>
                <span className="font-semibold text-emerald-400">
                  {(result.intent.confidence * 100).toFixed(0)}%
                </span>
              </div>
            </div>
          </div>

          {/* Task DAG Step Breakdown */}
          {result.plan && (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-bold text-gray-300 uppercase tracking-wider">
                  Task Execution Plan (DAG) — {result.plan.steps.length} Steps
                </h3>
                <span className="text-[11px] font-mono text-gray-400">
                  Estimated Provider Cost: ${result.plan.total_estimated_cost.toFixed(4)}
                </span>
              </div>

              <div className="space-y-2">
                {result.plan.steps.map((step, idx) => (
                  <div
                    key={step.id}
                    className="p-3 rounded-lg bg-surface-900 border border-surface-800 flex items-center justify-between gap-3 text-xs"
                  >
                    <div className="flex items-center gap-3">
                      <span className="w-5 h-5 rounded-full bg-surface-800 text-gray-400 font-mono text-[10px] flex items-center justify-center font-bold">
                        {idx + 1}
                      </span>
                      <div>
                        <p className="font-semibold text-gray-200">{step.name}</p>
                        <p className="font-mono text-[10px] text-gray-400">
                          tool: {step.tool_name}
                          {step.dependencies.length > 0 && (
                            <span className="ml-2 text-gray-500">
                              (deps: {step.dependencies.join(", ")})
                            </span>
                          )}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-3">
                      {step.status === "REJECTED_BY_POLICY" ? (
                        <span className="px-2 py-0.5 rounded bg-red-950 text-red-400 border border-red-800 text-[10px] font-bold flex items-center gap-1">
                          <ShieldAlert className="w-3 h-3" />
                          REJECTED BY POLICY
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded bg-surface-800 text-gray-300 font-mono text-[10px]">
                          {step.status}
                        </span>
                      )}
                      <span className="text-[11px] font-mono text-gray-500">
                        ${step.estimated_cost.toFixed(2)}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
