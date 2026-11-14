"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  Sparkles,
  BookOpen,
  Layers,
  Search,
  CheckCircle,
  AlertTriangle,
  Play,
  StopCircle,
  Shield,
  Activity,
  RefreshCw,
  GitBranch,
  Terminal,
  Cpu,
  Star,
  Clock,
  ArrowRight,
  TrendingUp,
  Sliders,
  Award,
  Zap,
  RotateCcw,
  FileCode,
  CheckCheck,
  XCircle,
  Flame,
} from "lucide-react";

const API_BASE = "/api/v1/skill-kingdom";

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

interface Skill {
  skill_id: string;
  skill_name: string;
  display_name: string;
  description: string;
  department_id: string;
  domain: string;
  category: string;
  version: string;
  risk_level: string;
  context_cost: number;
  token_budget: number;
  lifecycle_status: string;
  is_trusted: boolean;
  activation_count: number;
  success_count: number;
  failure_count: number;
  dependencies?: string[];
  instructions?: string;
}

interface OverviewData {
  total_skills: number;
  active_skills_count: number;
  total_domains: number;
  domains_breakdown: Record<string, number>;
  lifecycle_breakdown: Record<string, number>;
  timestamp: string;
}

const TABS = [
  { id: "overview", label: "Overview", icon: <Activity className="w-4 h-4" /> },
  { id: "domains", label: "Professional Domains", icon: <Layers className="w-4 h-4" /> },
  { id: "registry", label: "Skill Registry", icon: <BookOpen className="w-4 h-4" /> },
  { id: "explorer", label: "Skill Explorer", icon: <Search className="w-4 h-4" /> },
  { id: "active", label: "Active Skills", icon: <Zap className="w-4 h-4" /> },
  { id: "composition", label: "Skill Composition", icon: <GitBranch className="w-4 h-4" /> },
  { id: "runtime", label: "Skill Runtime", icon: <Play className="w-4 h-4" /> },
  { id: "evaluation", label: "Skill Evaluation", icon: <Award className="w-4 h-4" /> },
  { id: "security", label: "Security & Trust", icon: <Shield className="w-4 h-4" /> },
  { id: "evolution", label: "Skill Development & Gaps", icon: <Sparkles className="w-4 h-4" /> },
  { id: "analytics", label: "Execution Analytics", icon: <TrendingUp className="w-4 h-4" /> },
];

const statusBadge = (status: string) => {
  const map: Record<string, string> = {
    AVAILABLE: "bg-blue-100 text-blue-800",
    ACTIVE: "bg-green-100 text-green-800",
    LOADING: "bg-yellow-100 text-yellow-800",
    FAILED: "bg-red-100 text-red-800",
    DISABLED: "bg-gray-100 text-gray-700",
    READ: "bg-blue-100 text-blue-800",
    WRITE: "bg-orange-100 text-orange-800",
    DESTRUCTIVE: "bg-red-100 text-red-800",
  };
  return `inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${map[status] || "bg-gray-100 text-gray-700"}`;
};

export default function SkillKingdomDashboardView() {
  const [activeTab, setActiveTab] = useState("overview");
  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [selectedSkill, setSelectedSkill] = useState<Skill | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedDomain, setSelectedDomain] = useState<string>("ALL");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" } | null>(null);

  // Composition DAG state
  const [planQuery, setPlanQuery] = useState("Build an Android shopping application with Kotlin and Room database");
  const [compositionPlan, setCompositionPlan] = useState<any>(null);

  // Gap detection state
  const [gapDomain, setGapDomain] = useState("Software Engineering");
  const [gapCapability, setGapCapability] = useState("WebAssembly Rust Optimization");
  const [gapProposal, setGapProposal] = useState<any>(null);

  // Stage 12 Skill Evolution Control Center state
  const [evoSubTab, setEvoSubTab] = useState<"overview" | "runs" | "generation" | "refinement" | "sandbox" | "benchmark" | "approvals" | "regressions">("overview");
  const [evoTelemetry, setEvoTelemetry] = useState<any>(null);
  const [evoRuns, setEvoRuns] = useState<any[]>([]);
  const [evoCandidates, setEvoCandidates] = useState<any[]>([]);
  const [evoRegressions, setEvoRegressions] = useState<any[]>([]);
  const [selectedCandidate, setSelectedCandidate] = useState<any>(null);
  const [benchResult, setBenchResult] = useState<any>(null);
  const [sandboxLog, setSandboxLog] = useState<any>(null);

  // New Generation Inputs
  const [genDomain, setGenDomain] = useState("AI & Model Engineering");
  const [genCapability, setGenCapability] = useState("LoRA Weight Quantization");
  const [genPackageType, setGenPackageType] = useState("INSTRUCTION");

  // Refinement Inputs
  const [refineSkillName, setRefineSkillName] = useState("skill_fastapi_async");
  const [refineWeakness, setRefineWeakness] = useState("Reduce context cost by 15% and add connection pool error handling");

  // Rollback Inputs
  const [rollbackSkillName, setRollbackSkillName] = useState("");
  const [rollbackFromVer, setRollbackFromVer] = useState("");
  const [rollbackToVer, setRollbackToVer] = useState("");

  const showToast = (msg: string, type: "success" | "error" = "success") => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 3500);
  };

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, sk] = await Promise.allSettled([
        apiFetch("/overview"),
        apiFetch("/skills"),
      ]);
      if (ov.status === "fulfilled") setOverview(ov.value);
      if (sk.status === "fulfilled") setSkills(sk.value.skills || []);
    } catch (e: unknown) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 30000);
    return () => clearInterval(interval);
  }, [loadData]);

  const handleLoadSkill = async (name: string) => {
    try {
      await apiFetch(`/skills/${name}/load`, { method: "POST" });
      showToast(`Skill '${name}' loaded into ACTIVE state.`);
      loadData();
    } catch (e: unknown) {
      showToast(`Error: ${e}`, "error");
    }
  };

  const handleUnloadSkill = async (name: string) => {
    try {
      await apiFetch(`/skills/${name}/unload`, { method: "POST" });
      showToast(`Skill '${name}' unloaded.`);
      loadData();
    } catch (e: unknown) {
      showToast(`Error: ${e}`, "error");
    }
  };

  const handleEvaluateSkill = async (name: string) => {
    try {
      const res = await apiFetch(`/skills/${name}/evaluate`, { method: "POST" });
      showToast(`Evaluation completed. Overall score: ${res.overall_score} (${res.grade})`);
      loadData();
    } catch (e: unknown) {
      showToast(`Error: ${e}`, "error");
    }
  };

  const handleGeneratePlan = async () => {
    if (!planQuery.trim()) return;
    try {
      setLoading(true);
      const res = await apiFetch("/discover-and-plan", {
        method: "POST",
        body: JSON.stringify({ query: planQuery, context_budget: 16000 }),
      });
      setCompositionPlan(res);
      showToast(`Composition plan assembled: ${res.total_skills} skills, ${res.estimated_tokens} tokens.`);
    } catch (e: unknown) {
      showToast(`Planning failed: ${e}`, "error");
    } finally {
      setLoading(false);
    }
  };

  const handleDetectGap = async () => {
    try {
      const res = await apiFetch("/gaps/detect", {
        method: "POST",
        body: JSON.stringify({
          domain: gapDomain,
          department_id: "software_engineering",
          missing_capability: gapCapability,
        }),
      });
      setGapProposal(res);
      showToast(`Expertise gap detected & candidate skill synthesized!`);
    } catch (e: unknown) {
      showToast(`Error: ${e}`, "error");
    }
  };

  const handleApproveGap = async (gapId: string) => {
    try {
      await apiFetch(`/gaps/${gapId}/validate`, { method: "POST" });
      const res = await apiFetch(`/gaps/${gapId}/approve`, {
        method: "POST",
        body: JSON.stringify({ approver: "MASTER_CREATOR" }),
      });
      showToast(`Candidate skill validated and published to Skill Kingdom!`);
      setGapProposal(null);
      loadData();
    } catch (e: unknown) {
      showToast(`Approval failed: ${e}`, "error");
    }
  };

  // Stage 12 Evolution Handlers
  const loadEvolutionData = useCallback(async () => {
    try {
      const [tel, rns, cands, regs] = await Promise.allSettled([
        apiFetch("/evolution/overview"),
        apiFetch("/evolution/runs"),
        apiFetch("/evolution/candidates"),
        apiFetch("/evolution/regressions"),
      ]);
      if (tel.status === "fulfilled") setEvoTelemetry(tel.value);
      if (rns.status === "fulfilled") setEvoRuns(rns.value.runs || []);
      if (cands.status === "fulfilled") {
        setEvoCandidates(cands.value.candidates || []);
        if (cands.value.candidates?.length > 0 && !selectedCandidate) {
          setSelectedCandidate(cands.value.candidates[0]);
        }
      }
      if (regs.status === "fulfilled") setEvoRegressions(regs.value.regressions || []);
    } catch (e: unknown) {
      console.error("Evolution fetch error:", e);
    }
  }, [selectedCandidate]);

  useEffect(() => {
    if (activeTab === "evolution") {
      loadEvolutionData();
    }
  }, [activeTab, loadEvolutionData]);

  const handleGenerateEvoCandidate = async () => {
    try {
      const res = await apiFetch("/evolution/generate-candidate", {
        method: "POST",
        body: JSON.stringify({
          domain: genDomain,
          department_id: `dept_${genDomain.toLowerCase().replace(/[^a-z0-9]/g, "_")}`,
          missing_capability: genCapability,
          package_type: genPackageType,
        }),
      });
      showToast(`Candidate '${res.skill_name}' synthesized across ${genPackageType} schema!`);
      loadEvolutionData();
    } catch (e: unknown) {
      showToast(`Generation error: ${e}`, "error");
    }
  };

  const handleRefineProductionSkill = async () => {
    try {
      const res = await apiFetch("/evolution/refine-skill", {
        method: "POST",
        body: JSON.stringify({
          skill_name: refineSkillName,
          iteration: 1,
          weaknesses: [refineWeakness],
        }),
      });
      showToast(`Refinement draft v${res.candidate_version} created from ${refineSkillName}!`);
      loadEvolutionData();
    } catch (e: unknown) {
      showToast(`Refinement error: ${e}`, "error");
    }
  };

  const handleRunSandboxTest = async (candidateId: string) => {
    try {
      const res = await apiFetch("/evolution/sandbox-run", {
        method: "POST",
        body: JSON.stringify({ candidate_id: candidateId }),
      });
      setSandboxLog(res);
      showToast(`Sandbox run: ${res.passed_tests}/${res.total_tests} tests passed (Clean: ${res.security_clean})`);
      loadEvolutionData();
    } catch (e: unknown) {
      showToast(`Sandbox execution failed: ${e}`, "error");
    }
  };

  const handleBenchmarkCandidate = async (candidateId: string) => {
    try {
      const res = await apiFetch("/evolution/benchmark-comparison", {
        method: "POST",
        body: JSON.stringify({ candidate_id: candidateId }),
      });
      setBenchResult(res);
      showToast(`Benchmark complete: ${res.improvement_pct}% delta -> Recommendation: ${res.recommendation}`);
      loadEvolutionData();
    } catch (e: unknown) {
      showToast(`Benchmark failed: ${e}`, "error");
    }
  };

  const handleSecurityReviewCandidate = async (candidateId: string) => {
    try {
      const res = await apiFetch(`/evolution/candidates/${candidateId}/security-review`, {
        method: "POST",
      });
      showToast(`Guardian Review: ${res.security_status} (State: ${res.trust_state})`);
      loadEvolutionData();
    } catch (e: unknown) {
      showToast(`Security review failed: ${e}`, "error");
    }
  };

  const handleOwnerPromote = async (candidateId: string) => {
    try {
      const res = await apiFetch(`/evolution/candidates/${candidateId}/promote`, {
        method: "POST",
        body: JSON.stringify({ approver: "HUMAN_OWNER" }),
      });
      showToast(`PROMOTED! Candidate published as v${res.version} to active Skill Kingdom!`);
      loadEvolutionData();
      loadData();
    } catch (e: unknown) {
      showToast(`Promotion rejected: ${e}`, "error");
    }
  };

  const handleRollback = async () => {
    if (!rollbackSkillName || !rollbackToVer) {
      showToast("Please enter skill name and target rollback version.", "error");
      return;
    }
    try {
      const res = await apiFetch("/evolution/rollback", {
        method: "POST",
        body: JSON.stringify({
          skill_name: rollbackSkillName,
          current_version: rollbackFromVer || "current",
          target_version: rollbackToVer,
        }),
      });
      showToast(`Rollback SUCCESS: Restored ${res.skill_name} to v${res.restored_version}`);
      loadEvolutionData();
      loadData();
    } catch (e: unknown) {
      showToast(`Rollback failed: ${e}`, "error");
    }
  };

  const filteredSkills = skills.filter((s) => {
    const matchesSearch =
      s.skill_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      s.display_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      s.description.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesDomain = selectedDomain === "ALL" || s.domain === selectedDomain;
    return matchesSearch && matchesDomain;
  });

  const domainsList = Array.from(new Set(skills.map((s) => s.domain))).sort();

  return (
    <div className="flex flex-col h-full bg-gray-50">
      {/* Header */}
      <div className="bg-white border-b px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-lg flex items-center justify-center">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-gray-900">Full Skill Kingdom</h1>
            <p className="text-xs text-gray-500">Stage 11 — 18 Professional Domains & Specialized Expertise</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {loading && <RefreshCw className="w-4 h-4 text-indigo-500 animate-spin" />}
          <button onClick={loadData} className="flex items-center gap-1 px-3 py-1.5 text-xs bg-gray-100 border rounded hover:bg-gray-200">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="bg-white border-b overflow-x-auto">
        <div className="flex">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-1.5 px-4 py-3 text-sm whitespace-nowrap border-b-2 transition-colors ${
                activeTab === tab.id
                  ? "border-indigo-600 text-indigo-600 font-medium"
                  : "border-transparent text-gray-500 hover:text-gray-700"
              }`}
            >
              {tab.icon} {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Content Area */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {/* TAB 1: OVERVIEW */}
        {activeTab === "overview" && overview && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              {[
                { label: "Total Skills", value: overview.total_skills, icon: <BookOpen className="w-5 h-5 text-indigo-500" /> },
                { label: "Active in Context", value: overview.active_skills_count, icon: <Zap className="w-5 h-5 text-green-500" /> },
                { label: "Professional Domains", value: overview.total_domains, icon: <Layers className="w-5 h-5 text-purple-500" /> },
                { label: "Available Pools", value: overview.lifecycle_breakdown?.AVAILABLE || 0, icon: <CheckCircle className="w-5 h-5 text-blue-500" /> },
              ].map((stat) => (
                <div key={stat.label} className="bg-white border rounded-lg p-4 flex items-center gap-3 shadow-sm">
                  {stat.icon}
                  <div>
                    <div className="text-2xl font-bold text-gray-900">{stat.value}</div>
                    <div className="text-xs text-gray-500">{stat.label}</div>
                  </div>
                </div>
              ))}
            </div>

            <div className="bg-white border rounded-lg p-5 shadow-sm">
              <h3 className="font-semibold text-gray-800 text-sm mb-3">18 Domains Coverage Breakdown</h3>
              <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                {Object.entries(overview.domains_breakdown).map(([domain, count]) => (
                  <div key={domain} className="border rounded p-3 flex justify-between items-center bg-gray-50">
                    <span className="text-xs font-medium text-gray-700">{domain}</span>
                    <span className="text-xs bg-indigo-100 text-indigo-800 font-bold px-2 py-0.5 rounded-full">{count} skills</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* TAB 2: DOMAINS */}
        {activeTab === "domains" && (
          <div className="space-y-4">
            <h3 className="font-semibold text-gray-800 text-sm">Professional Domains (18 Departments Aligned)</h3>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {domainsList.map((dom) => {
                const domSkills = skills.filter((s) => s.domain === dom);
                return (
                  <div key={dom} className="bg-white border rounded-lg p-4 shadow-sm hover:border-indigo-300 transition-colors">
                    <div className="flex items-center justify-between mb-2">
                      <h4 className="font-bold text-sm text-gray-900">{dom}</h4>
                      <span className="text-xs bg-indigo-50 text-indigo-700 px-2 py-0.5 rounded">{domSkills.length} skills</span>
                    </div>
                    <p className="text-xs text-gray-500 mb-3">Department: {domSkills[0]?.department_id || "general"}</p>
                    <div className="space-y-1">
                      {domSkills.slice(0, 3).map((s) => (
                        <div key={s.skill_id} className="text-xs text-gray-700 truncate flex items-center gap-1.5">
                          <span className="w-1.5 h-1.5 rounded-full bg-indigo-400" />
                          {s.display_name}
                        </div>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* TAB 3: REGISTRY & SEARCH */}
        {(activeTab === "registry" || activeTab === "explorer") && (
          <div className="space-y-4">
            <div className="flex flex-col md:flex-row gap-3">
              <div className="relative flex-1">
                <Search className="w-4 h-4 absolute left-3 top-3 text-gray-400" />
                <input
                  type="text"
                  placeholder="Search skills by name, description, or keyword..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full pl-9 pr-4 py-2 border rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-white"
                />
              </div>
              <select
                value={selectedDomain}
                onChange={(e) => setSelectedDomain(e.target.value)}
                className="border rounded-lg px-3 py-2 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                <option value="ALL">All Domains ({skills.length})</option>
                {domainsList.map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </div>

            <div className="bg-white border rounded-lg overflow-hidden shadow-sm">
              <table className="w-full text-sm">
                <thead className="bg-gray-50 border-b">
                  <tr>
                    {["Skill Name", "Domain", "Cost", "Risk", "Status", "Actions"].map((h) => (
                      <th key={h} className="px-4 py-2 text-left text-xs font-semibold text-gray-600">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {filteredSkills.map((s) => (
                    <tr key={s.skill_id} className="border-b last:border-0 hover:bg-gray-50">
                      <td className="px-4 py-2.5">
                        <div className="font-semibold text-gray-900">{s.display_name}</div>
                        <div className="text-xs text-gray-400 font-mono">{s.skill_name}</div>
                      </td>
                      <td className="px-4 py-2 text-xs text-gray-600">{s.domain}</td>
                      <td className="px-4 py-2 text-xs text-gray-500 font-mono">~{s.context_cost}t</td>
                      <td className="px-4 py-2"><span className={statusBadge(s.risk_level)}>{s.risk_level}</span></td>
                      <td className="px-4 py-2"><span className={statusBadge(s.lifecycle_status)}>{s.lifecycle_status}</span></td>
                      <td className="px-4 py-2">
                        <div className="flex gap-2">
                          {s.lifecycle_status === "ACTIVE" ? (
                            <button onClick={() => handleUnloadSkill(s.skill_name)} className="text-xs text-red-600 hover:underline">Unload</button>
                          ) : (
                            <button onClick={() => handleLoadSkill(s.skill_name)} className="text-xs text-indigo-600 hover:underline">Load</button>
                          )}
                          <button onClick={() => handleEvaluateSkill(s.skill_name)} className="text-xs text-gray-600 hover:underline">Evaluate</button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* TAB: COMPOSITION */}
        {activeTab === "composition" && (
          <div className="space-y-4">
            <div className="bg-white border rounded-lg p-5 shadow-sm space-y-3">
              <h3 className="font-semibold text-gray-800 text-sm">Multi-Skill DAG Composition Engine</h3>
              <p className="text-xs text-gray-500">
                Enter an objective or mission. ULTRON will discover required skills, construct a dependency DAG, and enforce context budgets.
              </p>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={planQuery}
                  onChange={(e) => setPlanQuery(e.target.value)}
                  className="flex-1 border rounded px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 bg-white"
                />
                <button onClick={handleGeneratePlan} className="bg-indigo-600 text-white px-4 py-2 rounded text-sm hover:bg-indigo-700">
                  Assemble Plan
                </button>
              </div>
            </div>

            {compositionPlan && compositionPlan.dag && (
              <div className="bg-white border rounded-lg p-5 shadow-sm space-y-4">
                <div className="flex justify-between items-center border-b pb-3">
                  <div>
                    <h4 className="font-bold text-sm text-gray-900">Execution Plan ({compositionPlan.total_skills} skills)</h4>
                    <span className="text-xs text-gray-500">Estimated Tokens: {compositionPlan.estimated_tokens} / {compositionPlan.context_budget}</span>
                  </div>
                  <span className="text-xs bg-green-100 text-green-800 px-2.5 py-1 rounded-full font-bold">DAG Validated</span>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {compositionPlan.dag.nodes.map((node: any, idx: number) => (
                    <React.Fragment key={node.id}>
                      <div className="border border-indigo-200 bg-indigo-50 rounded-lg p-3 text-xs shadow-sm">
                        <div className="font-bold text-indigo-900">Step {node.step_order}: {node.display_name}</div>
                        <div className="text-indigo-600 font-mono text-[11px]">{node.domain} | ~{node.context_cost}t</div>
                      </div>
                      {idx < compositionPlan.dag.nodes.length - 1 && (
                        <ArrowRight className="w-4 h-4 text-gray-400" />
                      )}
                    </React.Fragment>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB: EVOLUTION CONTROL CENTER (Stage 12) */}
        {activeTab === "evolution" && (
          <div className="space-y-5">
            {/* Stage 12 Ecosystem Telemetry Ribbon */}
            <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
              <div className="bg-white border rounded-lg p-3 shadow-sm">
                <span className="text-[11px] text-gray-500 block uppercase font-semibold">Gaps Detected</span>
                <span className="text-xl font-bold text-purple-700">{evoTelemetry?.total_gaps_detected ?? 0}</span>
              </div>
              <div className="bg-white border rounded-lg p-3 shadow-sm">
                <span className="text-[11px] text-gray-500 block uppercase font-semibold">Evolution Runs</span>
                <span className="text-xl font-bold text-indigo-700">{evoTelemetry?.active_evolution_runs ?? evoRuns.length}</span>
              </div>
              <div className="bg-white border rounded-lg p-3 shadow-sm">
                <span className="text-[11px] text-gray-500 block uppercase font-semibold">Candidates</span>
                <span className="text-xl font-bold text-blue-700">{evoTelemetry?.total_candidates_generated ?? evoCandidates.length}</span>
              </div>
              <div className="bg-white border rounded-lg p-3 shadow-sm">
                <span className="text-[11px] text-gray-500 block uppercase font-semibold">12D Benchmarks</span>
                <span className="text-xl font-bold text-emerald-700">{evoTelemetry?.benchmarks_conducted ?? 0}</span>
              </div>
              <div className="bg-white border rounded-lg p-3 shadow-sm">
                <span className="text-[11px] text-gray-500 block uppercase font-semibold">Regressions</span>
                <span className="text-xl font-bold text-rose-700">{evoTelemetry?.regressions_detected ?? evoRegressions.length}</span>
              </div>
              <div className="bg-white border rounded-lg p-3 shadow-sm">
                <span className="text-[11px] text-gray-500 block uppercase font-semibold">Sandbox Safety</span>
                <span className="text-xs font-bold text-green-700 bg-green-50 px-2 py-0.5 rounded mt-1 inline-block">AST Isolated</span>
              </div>
            </div>

            {/* Sub-navigation */}
            <div className="flex flex-wrap items-center gap-1.5 border-b pb-2">
              {[
                { id: "overview", label: "Pipeline & Gaps" },
                { id: "runs", label: "Evolution Runs" },
                { id: "generation", label: "Candidate Generation" },
                { id: "refinement", label: "Refinement Studio" },
                { id: "sandbox", label: "Sandbox & Tests" },
                { id: "benchmark", label: "12D Benchmarks" },
                { id: "approvals", label: "Guardian Approvals" },
                { id: "regressions", label: "Regressions & Rollback" },
              ].map((sub) => (
                <button
                  key={sub.id}
                  onClick={() => setEvoSubTab(sub.id as any)}
                  className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                    evoSubTab === sub.id
                      ? "bg-purple-600 text-white shadow-sm"
                      : "bg-white text-gray-600 border hover:bg-gray-50"
                  }`}
                >
                  {sub.label}
                </button>
              ))}
            </div>

            {/* Sub-Tab 1: Overview & Gaps */}
            {evoSubTab === "overview" && (
              <div className="space-y-4">
                <div className="bg-white border rounded-lg p-5 shadow-sm space-y-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="font-semibold text-gray-800 text-sm">Intelligence Gap Detection Engine</h3>
                      <p className="text-xs text-gray-500">
                        Ingests mission execution failures, classifies root causes (Reasoning, Knowledge, Procedural, Tool), and synthesizes candidate proposals.
                      </p>
                    </div>
                    <span className="text-xs bg-purple-100 text-purple-800 px-2.5 py-1 rounded font-bold">Stage 12 Active</span>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <div>
                      <label className="text-xs text-gray-600 font-medium">Domain</label>
                      <input
                        type="text"
                        value={gapDomain}
                        onChange={(e) => setGapDomain(e.target.value)}
                        className="w-full border rounded px-3 py-1.5 text-sm bg-white"
                      />
                    </div>
                    <div>
                      <label className="text-xs text-gray-600 font-medium">Missing Capability</label>
                      <input
                        type="text"
                        value={gapCapability}
                        onChange={(e) => setGapCapability(e.target.value)}
                        className="w-full border rounded px-3 py-1.5 text-sm bg-white"
                      />
                    </div>
                  </div>
                  <button onClick={handleDetectGap} className="bg-purple-600 text-white px-4 py-2 rounded text-sm hover:bg-purple-700 flex items-center gap-1.5">
                    <Sparkles className="w-4 h-4" />
                    Detect Gap & Synthesize Candidate
                  </button>
                </div>

                {gapProposal && (
                  <div className="bg-white border rounded-lg p-5 shadow-sm space-y-3">
                    <div className="flex justify-between items-center">
                      <h4 className="font-bold text-sm text-gray-900">Candidate Skill: {gapProposal.proposed_skill_name}</h4>
                      <span className="text-xs bg-purple-100 text-purple-800 px-2 py-0.5 rounded font-medium">{gapProposal.status}</span>
                    </div>
                    <p className="text-xs text-gray-600">{gapProposal.proposed_manifest.description}</p>
                    <div className="bg-gray-50 rounded p-3 text-xs font-mono text-gray-700 overflow-x-auto max-h-48">
                      {JSON.stringify(gapProposal.proposed_manifest, null, 2)}
                    </div>
                    <div className="flex gap-2 pt-2">
                      <button onClick={() => handleApproveGap(gapProposal.gap_id)} className="bg-green-600 text-white px-3 py-1.5 rounded text-xs hover:bg-green-700">
                        Validate & Publish to Kingdom
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Sub-Tab 2: Evolution Runs */}
            {evoSubTab === "runs" && (
              <div className="bg-white border rounded-lg p-5 shadow-sm space-y-4">
                <div className="flex justify-between items-center border-b pb-3">
                  <div>
                    <h3 className="font-semibold text-gray-800 text-sm">Autonomous Evolution Cycles</h3>
                    <p className="text-xs text-gray-500">Track iterations, convergence, and token consumption.</p>
                  </div>
                  <button onClick={loadEvolutionData} className="border px-3 py-1 rounded text-xs text-gray-600 hover:bg-gray-50 flex items-center gap-1">
                    <RefreshCw className="w-3.5 h-3.5" /> Refresh
                  </button>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-gray-50 text-gray-600 font-semibold border-b">
                      <tr>
                        <th className="p-2.5">Run ID</th>
                        <th className="p-2.5">Skill Name</th>
                        <th className="p-2.5">Type</th>
                        <th className="p-2.5">Iteration</th>
                        <th className="p-2.5">Tokens</th>
                        <th className="p-2.5">Status</th>
                        <th className="p-2.5">Cost</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y text-gray-700">
                      {evoRuns.length === 0 ? (
                        <tr>
                          <td colSpan={7} className="p-4 text-center text-gray-400">No active evolution runs logged.</td>
                        </tr>
                      ) : (
                        evoRuns.map((r) => (
                          <tr key={r.run_id} className="hover:bg-gray-50">
                            <td className="p-2.5 font-mono text-indigo-600">{r.run_id.slice(0, 16)}...</td>
                            <td className="p-2.5 font-bold">{r.skill_name}</td>
                            <td className="p-2.5">{r.evolution_type}</td>
                            <td className="p-2.5">{r.current_iteration} / {r.max_iterations}</td>
                            <td className="p-2.5 font-mono">{r.tokens_consumed} / {r.token_budget}</td>
                            <td className="p-2.5">
                              <span className={`px-2 py-0.5 rounded text-[11px] font-bold ${
                                r.status === "COMPLETED" ? "bg-green-100 text-green-800" :
                                r.status === "CANCELLED" ? "bg-gray-100 text-gray-700" : "bg-blue-100 text-blue-800"
                              }`}>
                                {r.status}
                              </span>
                            </td>
                            <td className="p-2.5">${r.cost_estimate_usd}</td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* Sub-Tab 3: Candidate Generation */}
            {evoSubTab === "generation" && (
              <div className="bg-white border rounded-lg p-5 shadow-sm space-y-4">
                <h3 className="font-semibold text-gray-800 text-sm">Autonomous Skill Package Synthesis</h3>
                <p className="text-xs text-gray-500">
                  Generates complete schema-compliant skill packages across 4 core types (KNOWLEDGE, INSTRUCTION, WORKFLOW, EXECUTABLE).
                </p>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div>
                    <label className="text-xs text-gray-600 font-medium">Target Domain</label>
                    <input
                      type="text"
                      value={genDomain}
                      onChange={(e) => setGenDomain(e.target.value)}
                      className="w-full border rounded px-3 py-1.5 text-sm bg-white"
                    />
                  </div>
                  <div>
                    <label className="text-xs text-gray-600 font-medium">Capability / Specialty</label>
                    <input
                      type="text"
                      value={genCapability}
                      onChange={(e) => setGenCapability(e.target.value)}
                      className="w-full border rounded px-3 py-1.5 text-sm bg-white"
                    />
                  </div>
                  <div>
                    <label className="text-xs text-gray-600 font-medium">Package Type</label>
                    <select
                      value={genPackageType}
                      onChange={(e) => setGenPackageType(e.target.value)}
                      className="w-full border rounded px-3 py-1.5 text-sm bg-white"
                    >
                      <option value="INSTRUCTION">INSTRUCTION (Step-by-step reasoning)</option>
                      <option value="KNOWLEDGE">KNOWLEDGE (Domain conceptual facts)</option>
                      <option value="WORKFLOW">WORKFLOW (Multi-skill DAG chain)</option>
                      <option value="EXECUTABLE">EXECUTABLE (Sandboxed isolated algorithm)</option>
                    </select>
                  </div>
                </div>
                <button onClick={handleGenerateEvoCandidate} className="bg-indigo-600 text-white px-4 py-2 rounded text-sm hover:bg-indigo-700 flex items-center gap-1.5">
                  <Cpu className="w-4 h-4" /> Synthesize Complete Package & Tests
                </button>
              </div>
            )}

            {/* Sub-Tab 4: Refinement Studio */}
            {evoSubTab === "refinement" && (
              <div className="bg-white border rounded-lg p-5 shadow-sm space-y-4">
                <h3 className="font-semibold text-gray-800 text-sm">Existing Skill Refinement Studio</h3>
                <p className="text-xs text-gray-500">
                  Iteratively mutates and optimizes existing production skills. Preserves production immutability while preparing optimized drafts.
                </p>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div>
                    <label className="text-xs text-gray-600 font-medium">Target Production Skill</label>
                    <input
                      type="text"
                      value={refineSkillName}
                      onChange={(e) => setRefineSkillName(e.target.value)}
                      className="w-full border rounded px-3 py-1.5 text-sm bg-white"
                    />
                  </div>
                  <div>
                    <label className="text-xs text-gray-600 font-medium">Weaknesses & Edge Cases to Address</label>
                    <input
                      type="text"
                      value={refineWeakness}
                      onChange={(e) => setRefineWeakness(e.target.value)}
                      className="w-full border rounded px-3 py-1.5 text-sm bg-white"
                    />
                  </div>
                </div>
                <button onClick={handleRefineProductionSkill} className="bg-purple-600 text-white px-4 py-2 rounded text-sm hover:bg-purple-700 flex items-center gap-1.5">
                  <Sliders className="w-4 h-4" /> Generate Refined Iteration Draft
                </button>
              </div>
            )}

            {/* Sub-Tab 5: Sandbox & Tests */}
            {evoSubTab === "sandbox" && (
              <div className="space-y-4">
                <div className="bg-white border rounded-lg p-5 shadow-sm space-y-4">
                  <h3 className="font-semibold text-gray-800 text-sm">Isolated Development Sandbox & Test Battery</h3>
                  <p className="text-xs text-gray-500">
                    Executes candidate skills in an isolated AST sandbox, testing input/output boundaries, negative cases, prompt-injections, and secret isolation.
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {evoCandidates.slice(0, 8).map((cand) => (
                      <button
                        key={cand.candidate_id}
                        onClick={() => setSelectedCandidate(cand)}
                        className={`px-3 py-1.5 rounded text-xs border font-medium ${
                          selectedCandidate?.candidate_id === cand.candidate_id ? "bg-indigo-50 border-indigo-400 text-indigo-900" : "bg-gray-50 text-gray-700"
                        }`}
                      >
                        {cand.skill_name} ({cand.candidate_version})
                      </button>
                    ))}
                  </div>
                  {selectedCandidate && (
                    <div className="pt-2 flex gap-3">
                      <button
                        onClick={() => handleRunSandboxTest(selectedCandidate.candidate_id)}
                        className="bg-emerald-600 text-white px-4 py-2 rounded text-xs hover:bg-emerald-700 flex items-center gap-1.5"
                      >
                        <Play className="w-3.5 h-3.5" /> Run Sandbox Battery ({selectedCandidate.skill_name})
                      </button>
                    </div>
                  )}
                </div>

                {sandboxLog && (
                  <div className="bg-white border rounded-lg p-5 shadow-sm space-y-3">
                    <div className="flex justify-between items-center border-b pb-2">
                      <span className="font-bold text-sm text-gray-900">Sandbox Execution Report: {sandboxLog.skill_name}</span>
                      <span className={`px-2.5 py-0.5 rounded text-xs font-bold ${sandboxLog.sandbox_passed ? "bg-green-100 text-green-800" : "bg-red-100 text-red-800"}`}>
                        {sandboxLog.sandbox_passed ? "SANDBOX PASSED" : "SANDBOX FAILED"}
                      </span>
                    </div>
                    <div className="grid grid-cols-4 gap-2 text-xs">
                      <div>Pass Rate: <strong>{(sandboxLog.pass_rate * 100).toFixed(1)}%</strong></div>
                      <div>Passed: <strong>{sandboxLog.passed_tests}/{sandboxLog.total_tests}</strong></div>
                      <div>Duration: <strong>{sandboxLog.duration_ms}ms</strong></div>
                      <div>Security Clean: <strong className={sandboxLog.security_clean ? "text-green-600" : "text-red-600"}>{String(sandboxLog.security_clean)}</strong></div>
                    </div>
                    <div className="overflow-x-auto max-h-48 border rounded p-2 text-xs divide-y">
                      {sandboxLog.test_details?.map((t: any) => (
                        <div key={t.test_id} className="py-1 flex justify-between">
                          <span>{t.name} ({t.category})</span>
                          <span className={t.status === "PASSED" ? "text-green-600 font-bold" : "text-red-600 font-bold"}>{t.status}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Sub-Tab 6: Head-to-Head 12D Benchmarks */}
            {evoSubTab === "benchmark" && (
              <div className="space-y-4">
                <div className="bg-white border rounded-lg p-5 shadow-sm space-y-4">
                  <h3 className="font-semibold text-gray-800 text-sm">12-Dimensional Head-to-Head Tournament Benchmarks</h3>
                  <p className="text-xs text-gray-500">
                    Conducts comparative evaluations comparing candidate version against baseline across all 12 dimensions plus regression probability.
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {evoCandidates.slice(0, 8).map((cand) => (
                      <button
                        key={cand.candidate_id}
                        onClick={() => setSelectedCandidate(cand)}
                        className={`px-3 py-1.5 rounded text-xs border font-medium ${
                          selectedCandidate?.candidate_id === cand.candidate_id ? "bg-purple-50 border-purple-400 text-purple-900" : "bg-gray-50 text-gray-700"
                        }`}
                      >
                        {cand.skill_name} (v{cand.candidate_version})
                      </button>
                    ))}
                  </div>
                  {selectedCandidate && (
                    <button
                      onClick={() => handleBenchmarkCandidate(selectedCandidate.candidate_id)}
                      className="bg-indigo-600 text-white px-4 py-2 rounded text-xs hover:bg-indigo-700 flex items-center gap-1.5"
                    >
                      <Award className="w-4 h-4" /> Run 12D Comparative Tournament
                    </button>
                  )}
                </div>

                {benchResult && (
                  <div className="bg-white border rounded-lg p-5 shadow-sm space-y-3">
                    <div className="flex justify-between items-center border-b pb-2">
                      <span className="font-bold text-sm text-gray-900">Tournament Result: {benchResult.skill_name}</span>
                      <span className={`px-2.5 py-1 rounded text-xs font-bold ${
                        benchResult.recommendation === "PROMOTE" ? "bg-green-100 text-green-800" :
                        benchResult.recommendation === "REFINE_FURTHER" ? "bg-yellow-100 text-yellow-800" : "bg-red-100 text-red-800"
                      }`}>
                        Recommendation: {benchResult.recommendation}
                      </span>
                    </div>
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                      <div>Candidate Score: <strong>{benchResult.candidate_score}</strong></div>
                      <div>Baseline Score: <strong>{benchResult.baseline_score}</strong></div>
                      <div>Improvement: <strong>{benchResult.improvement_pct}%</strong></div>
                      <div>Regression Probability: <strong>{(benchResult.regression_probability * 100).toFixed(0)}%</strong></div>
                    </div>
                    <p className="text-xs text-gray-600 italic bg-gray-50 p-2 rounded">
                      Evaluator Notes: {benchResult.evaluator_notes}
                    </p>
                  </div>
                )}
              </div>
            )}

            {/* Sub-Tab 7: Guardian Section 20 Approvals */}
            {evoSubTab === "approvals" && (
              <div className="bg-white border rounded-lg p-5 shadow-sm space-y-4">
                <div className="flex justify-between items-center border-b pb-2">
                  <div>
                    <h3 className="font-semibold text-gray-800 text-sm">Guardian Section 20 Owner Authorization Queue</h3>
                    <p className="text-xs text-gray-500">Autonomous synthesis does not equal autonomous trust. Self-approval is strictly forbidden.</p>
                  </div>
                  <span className="text-xs bg-red-100 text-red-800 px-2 py-0.5 rounded font-bold">Two-Man Rule Enforced</span>
                </div>
                <div className="space-y-3">
                  {evoCandidates.length === 0 ? (
                    <p className="text-xs text-gray-400">No candidate skills pending approval.</p>
                  ) : (
                    evoCandidates.map((cand) => (
                      <div key={cand.candidate_id} className="border rounded-lg p-4 flex flex-col md:flex-row justify-between items-start md:items-center gap-3">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-sm text-gray-900">{cand.skill_name}</span>
                            <span className="text-xs bg-indigo-100 text-indigo-800 font-mono px-2 py-0.5 rounded">v{cand.candidate_version}</span>
                            <span className={`text-[11px] px-2 py-0.5 rounded font-bold ${
                              cand.trust_state === "APPROVED" ? "bg-green-100 text-green-800" :
                              cand.trust_state === "APPROVAL_PENDING" ? "bg-purple-100 text-purple-800" : "bg-yellow-100 text-yellow-800"
                            }`}>
                              {cand.trust_state}
                            </span>
                          </div>
                          <span className="text-xs text-gray-500 block mt-1">Provenance: {cand.provenance} | Risk: {cand.risk_level}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            onClick={() => handleSecurityReviewCandidate(cand.candidate_id)}
                            className="bg-blue-600 text-white px-3 py-1.5 rounded text-xs hover:bg-blue-700"
                          >
                            Security Review
                          </button>
                          <button
                            onClick={() => handleOwnerPromote(cand.candidate_id)}
                            className="bg-green-600 text-white px-3 py-1.5 rounded text-xs hover:bg-green-700 font-bold"
                          >
                            Owner Promote to Prod
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}

            {/* Sub-Tab 8: Regressions & Rollback */}
            {evoSubTab === "regressions" && (
              <div className="space-y-4">
                <div className="bg-white border rounded-lg p-5 shadow-sm space-y-4">
                  <h3 className="font-semibold text-gray-800 text-sm">Deterministic Immutable Rollback Engine</h3>
                  <p className="text-xs text-gray-500">
                    Instantly restore a prior immutable version of any production skill if performance degrades or security regressions arise.
                  </p>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                    <div>
                      <label className="text-xs text-gray-600 font-medium">Skill Name</label>
                      <input
                        type="text"
                        placeholder="e.g. skill_fastapi_async"
                        value={rollbackSkillName}
                        onChange={(e) => setRollbackSkillName(e.target.value)}
                        className="w-full border rounded px-3 py-1.5 text-sm bg-white"
                      />
                    </div>
                    <div>
                      <label className="text-xs text-gray-600 font-medium">Current Version</label>
                      <input
                        type="text"
                        placeholder="e.g. 1.1.0"
                        value={rollbackFromVer}
                        onChange={(e) => setRollbackFromVer(e.target.value)}
                        className="w-full border rounded px-3 py-1.5 text-sm bg-white"
                      />
                    </div>
                    <div>
                      <label className="text-xs text-gray-600 font-medium">Target Rollback Version</label>
                      <input
                        type="text"
                        placeholder="e.g. 1.0.0"
                        value={rollbackToVer}
                        onChange={(e) => setRollbackToVer(e.target.value)}
                        className="w-full border rounded px-3 py-1.5 text-sm bg-white"
                      />
                    </div>
                  </div>
                  <button onClick={handleRollback} className="bg-rose-600 text-white px-4 py-2 rounded text-sm hover:bg-rose-700 flex items-center gap-1.5">
                    <RotateCcw className="w-4 h-4" /> Execute Rollback & Update Production
                  </button>
                </div>

                <div className="bg-white border rounded-lg p-5 shadow-sm space-y-3">
                  <h4 className="font-bold text-sm text-gray-900">Detected Production Regression Events</h4>
                  {evoRegressions.length === 0 ? (
                    <p className="text-xs text-gray-400">Zero active regressions detected. Production skills operating normally.</p>
                  ) : (
                    evoRegressions.map((reg) => (
                      <div key={reg.regression_id} className="border border-rose-200 bg-rose-50 rounded-lg p-3 text-xs flex justify-between items-center">
                        <div>
                          <span className="font-bold text-rose-900">{reg.skill_name} (Active v{reg.active_version})</span>
                          <span className="block text-rose-700 mt-0.5">{reg.evidence_summary}</span>
                        </div>
                        <span className="bg-rose-200 text-rose-900 px-2 py-1 rounded font-bold">
                          Rollback to v{reg.recommended_rollback_version} recommended
                        </span>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB: SECURITY & GUARDIAN */}
        {activeTab === "security" && (
          <div className="space-y-4">
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 text-xs text-blue-900 space-y-1">
              <div className="font-bold flex items-center gap-1.5">
                <Shield className="w-4 h-4 text-blue-600" />
                Guardian Section 20 Skill Security Policy
              </div>
              <p>
                All skills operate under strict Guardian Section 20 policy gating. Skills cannot execute destructive operations
                without human authorization, bypass prompt-injection filters, or leak secrets outside the Credential Vault.
              </p>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {[
                { title: "Zero Secrets in Manifests", desc: "Credentials must never be hardcoded in instructions or manifests.", status: "VERIFIED" },
                { title: "Prompt Injection Defenses", desc: "Pattern filters sanitize instructions and reject override payloads.", status: "ACTIVE" },
                { title: "Destructive Risk Gating", desc: "Destructive skills strictly require Section 20 Human Approval.", status: "ENFORCED" },
              ].map((card) => (
                <div key={card.title} className="bg-white border rounded-lg p-4 shadow-sm">
                  <span className="text-xs bg-green-100 text-green-800 font-bold px-2 py-0.5 rounded">{card.status}</span>
                  <h4 className="font-bold text-sm text-gray-900 mt-2">{card.title}</h4>
                  <p className="text-xs text-gray-500 mt-1">{card.desc}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Toast Notification */}
      {toast && (
        <div className={`fixed bottom-4 right-4 px-4 py-2 rounded-lg shadow-lg text-sm text-white ${toast.type === "error" ? "bg-red-600" : "bg-green-600"}`}>
          {toast.msg}
        </div>
      )}
    </div>
  );
}
