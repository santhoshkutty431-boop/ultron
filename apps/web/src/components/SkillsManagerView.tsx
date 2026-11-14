"use client";

import React, { useEffect, useState } from "react";
import {
  Wrench,
  Search,
  RefreshCw,
  CheckCircle2,
  AlertTriangle,
  Layers,
  BookOpen,
  Code,
  Terminal,
  Cpu,
  FileText,
  BarChart2,
  Sparkles,
  ShieldCheck,
  Eye,
  Sliders,
  Check,
  X,
  Play,
} from "lucide-react";

interface SkillItem {
  name: string;
  description: string;
  category: string;
  version: string;
  status: string;
  tags: string[];
  pack: string;
  is_enabled: boolean;
  path: string;
}

interface SkillsStatus {
  status: string;
  skills_root: string;
  total_skills: number;
  active_skills: number;
  disabled_skills: number;
  categories: Record<string, number>;
  issues_count: number;
  issues: Array<{ path: string; severity: string; message: string }>;
}

const CATEGORY_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  "computer-operation": Terminal,
  "research-knowledge": BookOpen,
  "coding-development": Code,
  "writing-communication": FileText,
  "productivity-automation": Sliders,
  "data-analysis": BarChart2,
  "troubleshooting-maintenance": Cpu,
  "creative-production": Sparkles,
};

export default function SkillsManagerView() {
  const [skills, setSkills] = useState<SkillItem[]>([]);
  const [statusData, setStatusData] = useState<SkillsStatus | null>(null);
  const [selectedCategory, setSelectedCategory] = useState<string>("all");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [selectedSkill, setSelectedSkill] = useState<SkillItem | null>(null);
  const [skillInstructions, setSkillInstructions] = useState<string | null>(null);
  const [isLoadingInstructions, setIsLoadingInstructions] = useState<boolean>(false);

  // Two-stage evaluator modal state
  const [evaluatorOpen, setEvaluatorOpen] = useState<boolean>(false);
  const [evaluatorPrompt, setEvaluatorPrompt] = useState<string>(
    "Diagnose application crash and inspect system configuration"
  );
  const [evaluatorResult, setEvaluatorResult] = useState<any>(null);
  const [isEvaluating, setIsEvaluating] = useState<boolean>(false);

  const fetchSkillsAndStatus = async () => {
    setIsLoading(true);
    try {
      const [skillsRes, statusRes] = await Promise.all([
        fetch("/api/v1/skills?include_disabled=true"),
        fetch("/api/v1/skills/status"),
      ]);
      if (skillsRes.ok) {
        const data = await skillsRes.json();
        setSkills(data);
      }
      if (statusRes.ok) {
        const sData = await statusRes.json();
        setStatusData(sData);
      }
    } catch (err) {
      console.error("Failed to fetch skills data:", err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchSkillsAndStatus();
  }, []);

  const handleRefresh = async () => {
    setIsLoading(true);
    try {
      await fetch("/api/v1/skills/refresh", { method: "POST" });
      await fetchSkillsAndStatus();
    } catch (err) {
      console.error("Failed to refresh skills:", err);
    } finally {
      setIsLoading(false);
    }
  };

  const handleToggle = async (name: string, currentState: boolean) => {
    try {
      const res = await fetch(`/api/v1/skills/${name}/toggle`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ is_enabled: !currentState }),
      });
      if (res.ok) {
        setSkills((prev) =>
          prev.map((s) => (s.name === name ? { ...s, is_enabled: !currentState } : s))
        );
      }
    } catch (err) {
      console.error("Failed to toggle skill:", err);
    }
  };

  const handleInspect = async (skill: SkillItem) => {
    setSelectedSkill(skill);
    setIsLoadingInstructions(true);
    try {
      const res = await fetch(
        `/api/v1/skills/${skill.name}?include_instructions=true`
      );
      if (res.ok) {
        const data = await res.json();
        setSkillInstructions(data.instructions || "No instructions found.");
      }
    } catch (err) {
      setSkillInstructions("Failed to load skill instructions from server.");
    } finally {
      setIsLoadingInstructions(false);
    }
  };

  const handleRunEvaluation = async () => {
    if (!evaluatorPrompt.trim()) return;
    setIsEvaluating(true);
    setEvaluatorResult(null);
    try {
      const res = await fetch("/api/v1/skills/evaluate-plan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: evaluatorPrompt, max_skills: 3 }),
      });
      if (res.ok) {
        const data = await res.json();
        setEvaluatorResult(data);
      }
    } catch (err) {
      console.error("Evaluation error:", err);
    } finally {
      setIsEvaluating(false);
    }
  };

  const categories = statusData?.categories ? Object.keys(statusData.categories) : [];
  const filteredSkills = skills.filter((s) => {
    const matchesCategory =
      selectedCategory === "all" || s.category.toLowerCase() === selectedCategory.toLowerCase();
    const matchesQuery =
      searchQuery === "" ||
      s.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      s.description.toLowerCase().includes(searchQuery.toLowerCase());
    return matchesCategory && matchesQuery;
  });

  return (
    <div className="p-8 max-w-7xl mx-auto space-y-8 animate-fade-in text-gray-100">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-surface-800 pb-6">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-purple-500/10 text-purple-400 border border-purple-500/20">
              <Wrench className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
                ULTRON Skills System
                <span className="text-xs px-2.5 py-0.5 rounded-full bg-purple-500/20 text-purple-300 font-semibold border border-purple-500/30">
                  51 Foundational Skills
                </span>
              </h1>
              <p className="text-sm text-gray-400 mt-0.5">
                On-demand expertise loading, metadata discovery, and bounded context assembler under ULTRON Core.
              </p>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => setEvaluatorOpen(true)}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-surface-800 hover:bg-surface-700 text-gray-200 text-sm font-medium border border-surface-700 transition"
          >
            <Play className="w-4 h-4 text-purple-400" />
            Agent Test Evaluator
          </button>
          <button
            onClick={handleRefresh}
            disabled={isLoading}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-500 text-white text-sm font-medium shadow-lg shadow-purple-600/20 transition disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${isLoading ? "animate-spin" : ""}`} />
            Refresh Registry
          </button>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 flex items-center justify-between">
          <div>
            <p className="text-xs uppercase tracking-wider text-gray-400 font-medium">Total Skills</p>
            <h3 className="text-2xl font-bold text-white mt-1">
              {statusData ? statusData.total_skills : skills.length}
            </h3>
            <p className="text-xs text-gray-500 mt-1">Foundational Pack v1</p>
          </div>
          <div className="p-3 bg-purple-500/10 rounded-lg text-purple-400">
            <Layers className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 flex items-center justify-between">
          <div>
            <p className="text-xs uppercase tracking-wider text-gray-400 font-medium">Active / Enabled</p>
            <h3 className="text-2xl font-bold text-emerald-400 mt-1">
              {statusData ? statusData.active_skills : skills.filter((s) => s.is_enabled).length}
            </h3>
            <p className="text-xs text-emerald-500/80 mt-1">Available for Orchestration</p>
          </div>
          <div className="p-3 bg-emerald-500/10 rounded-lg text-emerald-400">
            <CheckCircle2 className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 flex items-center justify-between">
          <div>
            <p className="text-xs uppercase tracking-wider text-gray-400 font-medium">Core Categories</p>
            <h3 className="text-2xl font-bold text-indigo-400 mt-1">
              {categories.length || 8}
            </h3>
            <p className="text-xs text-gray-500 mt-1">Operation to Creative</p>
          </div>
          <div className="p-3 bg-indigo-500/10 rounded-lg text-indigo-400">
            <Sliders className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 flex items-center justify-between">
          <div>
            <p className="text-xs uppercase tracking-wider text-gray-400 font-medium">Validation Issues</p>
            <h3 className="text-2xl font-bold text-white mt-1">
              {statusData ? statusData.issues_count : 0}
            </h3>
            <p className="text-xs text-emerald-400 mt-1">All Frontmatter Valid</p>
          </div>
          <div className="p-3 bg-emerald-500/10 rounded-lg text-emerald-400">
            <ShieldCheck className="w-6 h-6" />
          </div>
        </div>
      </div>

      {/* Category Pills & Search */}
      <div className="space-y-4">
        <div className="flex flex-col md:flex-row items-center justify-between gap-4">
          {/* Search Box */}
          <div className="relative w-full md:w-96">
            <Search className="w-4 h-4 text-gray-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search skills (e.g. debugging, translation, audio)..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full bg-surface-900 border border-surface-800 rounded-lg pl-10 pr-4 py-2 text-sm text-gray-100 placeholder-gray-500 focus:outline-none focus:border-purple-500"
            />
          </div>

          <div className="text-xs text-gray-400">
            Showing <span className="font-semibold text-white">{filteredSkills.length}</span> of{" "}
            {skills.length} skills
          </div>
        </div>

        {/* Category Tabs */}
        <div className="flex items-center gap-2 overflow-x-auto pb-2 scrollbar-thin">
          <button
            onClick={() => setSelectedCategory("all")}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition ${
              selectedCategory === "all"
                ? "bg-purple-600 text-white"
                : "bg-surface-850 text-gray-400 hover:text-gray-200 border border-surface-800"
            }`}
          >
            All Categories ({skills.length})
          </button>
          {categories.map((cat) => {
            const Icon = CATEGORY_ICONS[cat] || Wrench;
            const count = statusData?.categories[cat] || 0;
            return (
              <button
                key={cat}
                onClick={() => setSelectedCategory(cat)}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition ${
                  selectedCategory === cat
                    ? "bg-purple-600 text-white"
                    : "bg-surface-850 text-gray-400 hover:text-gray-200 border border-surface-800"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span className="capitalize">{cat.replace("-", " ")}</span>
                <span className="opacity-70">({count})</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Skills Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {filteredSkills.map((skill) => {
          const Icon = CATEGORY_ICONS[skill.category] || Wrench;
          return (
            <div
              key={skill.name}
              className={`bg-surface-850 border rounded-xl p-5 flex flex-col justify-between transition hover:border-surface-700 ${
                skill.is_enabled ? "border-surface-800" : "border-surface-800/40 opacity-60"
              }`}
            >
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <div className="p-2 rounded-lg bg-surface-800 text-purple-400 border border-surface-700">
                      <Icon className="w-4 h-4" />
                    </div>
                    <div>
                      <h4 className="font-semibold text-white text-sm">{skill.name}</h4>
                      <span className="text-[11px] text-gray-400 capitalize">
                        {skill.category.replace("-", " ")}
                      </span>
                    </div>
                  </div>
                  <span
                    className={`text-[10px] uppercase font-bold px-2 py-0.5 rounded ${
                      skill.is_enabled
                        ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                        : "bg-gray-800 text-gray-400"
                    }`}
                  >
                    {skill.is_enabled ? "Active" : "Disabled"}
                  </span>
                </div>

                <p className="text-xs text-gray-300 mt-3 line-clamp-3 leading-relaxed">
                  {skill.description}
                </p>
              </div>

              <div className="mt-5 pt-4 border-t border-surface-800 flex items-center justify-between">
                <button
                  onClick={() => handleInspect(skill)}
                  className="flex items-center gap-1.5 text-xs text-purple-400 hover:text-purple-300 font-medium transition"
                >
                  <Eye className="w-3.5 h-3.5" />
                  Inspect Instructions
                </button>

                <button
                  onClick={() => handleToggle(skill.name, skill.is_enabled)}
                  className={`text-xs px-2.5 py-1 rounded font-medium transition flex items-center gap-1 ${
                    skill.is_enabled
                      ? "bg-surface-800 text-gray-300 hover:bg-surface-700"
                      : "bg-purple-600 text-white hover:bg-purple-500"
                  }`}
                >
                  {skill.is_enabled ? (
                    <>
                      <X className="w-3 h-3 text-red-400" /> Disable
                    </>
                  ) : (
                    <>
                      <Check className="w-3 h-3" /> Enable
                    </>
                  )}
                </button>
              </div>
            </div>
          );
        })}
      </div>

      {/* Instruction Inspector Modal */}
      {selectedSkill && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-surface-900 border border-surface-800 rounded-2xl max-w-3xl w-full max-h-[85vh] flex flex-col shadow-2xl">
            <div className="p-5 border-b border-surface-800 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-purple-500/10 rounded-lg text-purple-400">
                  <BookOpen className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-bold text-white text-base">{selectedSkill.name}</h3>
                  <p className="text-xs text-gray-400">Category: {selectedSkill.category} | Version: {selectedSkill.version}</p>
                </div>
              </div>
              <button
                onClick={() => {
                  setSelectedSkill(null);
                  setSkillInstructions(null);
                }}
                className="p-1 rounded-lg text-gray-400 hover:text-white hover:bg-surface-800"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 overflow-y-auto space-y-4">
              <div className="bg-surface-850 p-4 rounded-xl border border-surface-800">
                <p className="text-xs uppercase tracking-wider text-gray-400 font-semibold mb-1">
                  Description
                </p>
                <p className="text-sm text-gray-200">{selectedSkill.description}</p>
              </div>

              <div>
                <p className="text-xs uppercase tracking-wider text-gray-400 font-semibold mb-2">
                  Instruction Body (SKILL.md)
                </p>
                {isLoadingInstructions ? (
                  <div className="p-8 text-center text-sm text-gray-400 flex items-center justify-center gap-2">
                    <RefreshCw className="w-4 h-4 animate-spin text-purple-400" />
                    Loading instruction document on-demand...
                  </div>
                ) : (
                  <pre className="p-4 bg-surface-950 rounded-xl border border-surface-800 text-xs text-gray-300 whitespace-pre-wrap font-mono leading-relaxed max-h-96 overflow-y-auto">
                    {skillInstructions}
                  </pre>
                )}
              </div>
            </div>

            <div className="p-4 border-t border-surface-800 flex justify-end">
              <button
                onClick={() => {
                  setSelectedSkill(null);
                  setSkillInstructions(null);
                }}
                className="px-4 py-2 rounded-lg bg-surface-800 text-gray-300 text-sm font-medium hover:bg-surface-700"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Two-Stage Agent Evaluator Modal */}
      {evaluatorOpen && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-surface-900 border border-surface-800 rounded-2xl max-w-3xl w-full max-h-[90vh] flex flex-col shadow-2xl">
            <div className="p-5 border-b border-surface-800 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-indigo-500/10 rounded-lg text-indigo-400">
                  <Play className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-bold text-white text-base">ULTRON Two-Stage Reasoning Test</h3>
                  <p className="text-xs text-gray-400">
                    Intent Assessment &rarr; Candidate Skill Search &rarr; Connector Hub Tools &rarr; Section 20 Gate
                  </p>
                </div>
              </div>
              <button
                onClick={() => setEvaluatorOpen(false)}
                className="p-1 rounded-lg text-gray-400 hover:text-white hover:bg-surface-800"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 overflow-y-auto space-y-5">
              <div>
                <label className="block text-xs uppercase tracking-wider text-gray-400 font-semibold mb-2">
                  Test Prompt
                </label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={evaluatorPrompt}
                    onChange={(e) => setEvaluatorPrompt(e.target.value)}
                    className="flex-1 bg-surface-850 border border-surface-800 rounded-lg px-4 py-2 text-sm text-gray-100 focus:outline-none focus:border-indigo-500"
                  />
                  <button
                    onClick={handleRunEvaluation}
                    disabled={isEvaluating}
                    className="px-5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition disabled:opacity-50 flex items-center gap-2"
                  >
                    {isEvaluating ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
                    Evaluate
                  </button>
                </div>
              </div>

              {evaluatorResult && (
                <div className="space-y-4 animate-fade-in">
                  <div className="p-4 bg-surface-850 rounded-xl border border-surface-800 space-y-2">
                    <p className="text-xs uppercase tracking-wider text-gray-400 font-semibold">
                      Stage 1: Intent & Triviality
                    </p>
                    <div className="flex items-center gap-3">
                      <span className="text-xs font-mono bg-surface-800 px-2.5 py-1 rounded text-purple-300">
                        Intent: {evaluatorResult.task_intent}
                      </span>
                      <span className="text-xs px-2.5 py-1 rounded bg-surface-800 text-gray-300">
                        Trivial: {evaluatorResult.is_trivial ? "Yes (Direct answer)" : "No (Autonomous flow)"}
                      </span>
                    </div>
                    {evaluatorResult.direct_response && (
                      <p className="text-sm text-emerald-300 mt-2 bg-emerald-500/10 p-3 rounded-lg border border-emerald-500/20">
                        {evaluatorResult.direct_response}
                      </p>
                    )}
                  </div>

                  {!evaluatorResult.is_trivial && (
                    <>
                      <div className="p-4 bg-surface-850 rounded-xl border border-surface-800 space-y-2">
                        <p className="text-xs uppercase tracking-wider text-gray-400 font-semibold">
                          Stage 2: Matched Skills ({evaluatorResult.selected_skills?.length || 0})
                        </p>
                        <div className="flex flex-wrap gap-2">
                          {evaluatorResult.selected_skills?.map((name: string) => (
                            <span
                              key={name}
                              className="text-xs px-3 py-1 rounded-full bg-purple-500/20 text-purple-300 border border-purple-500/30 font-medium"
                            >
                              {name}
                            </span>
                          ))}
                        </div>
                      </div>

                      <div className="p-4 bg-surface-850 rounded-xl border border-surface-800 space-y-2">
                        <p className="text-xs uppercase tracking-wider text-gray-400 font-semibold">
                          Connected Tools (Universal Connectors Hub)
                        </p>
                        {evaluatorResult.discovered_tools?.length > 0 ? (
                          <div className="space-y-2">
                            {evaluatorResult.discovered_tools.map((tool: any) => (
                              <div
                                key={tool.tool_id || tool.name}
                                className="flex items-center justify-between p-2.5 rounded bg-surface-900 border border-surface-800 text-xs"
                              >
                                <div>
                                  <span className="font-semibold text-white">{tool.name}</span>
                                  <p className="text-gray-400 text-[11px]">{tool.description}</p>
                                </div>
                                <span className="px-2 py-0.5 rounded font-mono text-[10px] bg-surface-800 text-gray-300">
                                  {tool.risk_level}
                                </span>
                              </div>
                            ))}
                          </div>
                        ) : (
                          <p className="text-xs text-gray-500">No external connector tools required for this step.</p>
                        )}
                      </div>

                      <div className="p-4 bg-surface-850 rounded-xl border border-surface-800">
                        <p className="text-xs uppercase tracking-wider text-gray-400 font-semibold mb-1">
                          Section 20 Human Approval Check
                        </p>
                        {evaluatorResult.requires_human_approval ? (
                          <div className="flex items-center gap-2 text-amber-400 text-xs bg-amber-500/10 p-3 rounded-lg border border-amber-500/20">
                            <AlertTriangle className="w-4 h-4 shrink-0" />
                            <span>
                              {evaluatorResult.approval_reasons?.join("; ") || "Approval required"}
                            </span>
                          </div>
                        ) : (
                          <div className="flex items-center gap-2 text-emerald-400 text-xs bg-emerald-500/10 p-3 rounded-lg border border-emerald-500/20">
                            <ShieldCheck className="w-4 h-4 shrink-0" />
                            <span>Auto-executable: Read-only safe action under owner policy.</span>
                          </div>
                        )}
                      </div>
                    </>
                  )}
                </div>
              )}
            </div>

            <div className="p-4 border-t border-surface-800 flex justify-end">
              <button
                onClick={() => setEvaluatorOpen(false)}
                className="px-4 py-2 rounded-lg bg-surface-800 text-gray-300 text-sm font-medium hover:bg-surface-700"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
