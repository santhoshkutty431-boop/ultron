"use client";

import React, { useEffect, useState } from "react";
import {
  Brain,
  Database,
  Search,
  FileText,
  Shield,
  ShieldAlert,
  Trash2,
  RefreshCw,
  Plus,
  Layers,
  Activity,
  CheckCircle2,
  AlertTriangle,
  Clock,
  ArrowRight,
  Lock,
  Unlock,
  Tag,
  Filter,
  Sparkles,
  Upload,
  BookOpen,
  Cpu,
  History,
  FileCheck,
  ChevronRight,
  ExternalLink,
} from "lucide-react";

type TabId =
  | "overview"
  | "user"
  | "project"
  | "episodic"
  | "knowledge"
  | "explorer"
  | "governance";

interface MemoryStats {
  total_memories: number;
  active_memories: number;
  archived_memories: number;
  by_type: Record<string, number>;
  by_sensitivity: Record<string, number>;
  total_chunks: number;
  vector_index_size: number;
  embedding_dimension: number;
  embedding_provider: string;
}

interface MemoryItem {
  id: string;
  memory_type: string;
  category: string;
  title: string;
  content: string;
  summary?: string;
  sensitivity: string;
  owner_isolated: boolean;
  project_id?: string;
  mission_id?: string;
  verification_status: string;
  access_count: number;
  created_at: string;
  expires_at?: string;
  metadata?: Record<string, any>;
  score?: number;
}

interface DocumentChunk {
  id: string;
  document_name: string;
  chunk_index: number;
  page_number?: number;
  section_title?: string;
  text_content: string;
  sanitization_applied: boolean;
  token_count: number;
  citation?: string;
  score?: number;
}

export default function MemoryDashboardView() {
  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [stats, setStats] = useState<MemoryStats | null>(null);
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Search & Explorer state
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<MemoryItem[]>([]);
  const [searchTypeFilter, setSearchTypeFilter] = useState<string>("ALL");
  const [searching, setSearching] = useState(false);

  // Grounded RAG query state
  const [ragQuery, setRagQuery] = useState("");
  const [ragContext, setRagContext] = useState<string | null>(null);
  const [ragCitations, setRagCitations] = useState<string[]>([]);
  const [queryingRag, setQueryingRag] = useState(false);

  // Ingestion form state
  const [docName, setDocName] = useState("");
  const [docContent, setDocContent] = useState("");
  const [docType, setDocType] = useState("MARKDOWN");
  const [docProject, setDocProject] = useState("ultron");
  const [ingesting, setIngesting] = useState(false);

  // Create Memory Modal / Form
  const [newMemType, setNewMemType] = useState("USER");
  const [newMemTitle, setNewMemTitle] = useState("");
  const [newMemContent, setNewMemContent] = useState("");
  const [newMemCategory, setNewMemCategory] = useState("preference");
  const [newMemSensitivity, setNewMemSensitivity] = useState("INTERNAL");
  const [newMemConsent, setNewMemConsent] = useState(true);
  const [savingMemory, setSavingMemory] = useState(false);

  // Fetch memory system statistics
  const fetchStats = async () => {
    try {
      const res = await fetch("/api/v1/memory/stats");
      if (res.ok) {
        const data = await res.json();
        setStats(data);
      }
    } catch (err) {
      console.warn("Failed to fetch memory stats", err);
    }
  };

  // Fetch memories list by type
  const fetchMemories = async (type?: string) => {
    setLoading(true);
    setErrorMsg(null);
    try {
      let url = "/api/v1/memory/list?limit=50";
      if (type && type !== "ALL") {
        url += `&memory_type=${type}`;
      }
      const res = await fetch(url);
      if (res.ok) {
        const data = await res.json();
        setMemories(data);
      }
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to load memories");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStats();
    if (activeTab === "user") fetchMemories("USER");
    else if (activeTab === "project") fetchMemories("PROJECT");
    else if (activeTab === "episodic") fetchMemories("EPISODIC");
    else fetchMemories();
  }, [activeTab]);

  // Execute hybrid search
  const handleSearch = async () => {
    if (!searchQuery.trim()) return;
    setSearching(true);
    setErrorMsg(null);
    try {
      const res = await fetch("/api/v1/memory/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: searchQuery,
          memory_types: searchTypeFilter === "ALL" ? null : [searchTypeFilter],
          limit: 10,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setSearchResults(data);
      } else {
        setErrorMsg("Search query returned an error");
      }
    } catch (err: any) {
      setErrorMsg(err.message || "Search failed");
    } finally {
      setSearching(false);
    }
  };

  // Execute Grounded RAG query
  const handleRagQuery = async () => {
    if (!ragQuery.trim()) return;
    setQueryingRag(true);
    setRagContext(null);
    setRagCitations([]);
    try {
      const res = await fetch("/api/v1/memory/rag/query", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: ragQuery,
          project_id: docProject || undefined,
          limit: 5,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setRagContext(data.context);
        setRagCitations(data.citations || []);
      }
    } catch (err: any) {
      setErrorMsg(err.message || "RAG query failed");
    } finally {
      setQueryingRag(false);
    }
  };

  // Submit document ingestion
  const handleIngestDocument = async () => {
    if (!docName.trim() || !docContent.trim()) {
      setErrorMsg("Please provide both document name and text content");
      return;
    }
    setIngesting(true);
    setErrorMsg(null);
    setSuccessMsg(null);
    try {
      const res = await fetch("/api/v1/memory/ingest/text", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_name: docName,
          text_content: docContent,
          file_type: docType,
          project_id: docProject,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setSuccessMsg(`Document ingested successfully: ${data.chunk_count} chunks indexed with security shielding`);
        setDocName("");
        setDocContent("");
        fetchStats();
      } else {
        const err = await res.json();
        setErrorMsg(err.detail || "Document ingestion failed");
      }
    } catch (err: any) {
      setErrorMsg(err.message || "Document ingestion failed");
    } finally {
      setIngesting(false);
    }
  };

  // Save new memory
  const handleSaveMemory = async () => {
    if (!newMemTitle.trim() || !newMemContent.trim()) {
      setErrorMsg("Title and content are required");
      return;
    }
    setSavingMemory(true);
    setErrorMsg(null);
    try {
      const res = await fetch("/api/v1/memory/write", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          memory_type: newMemType,
          category: newMemCategory,
          title: newMemTitle,
          content: newMemContent,
          sensitivity: newMemSensitivity,
          user_consent: newMemConsent,
          project_id: newMemType === "PROJECT" ? docProject : undefined,
        }),
      });
      if (res.ok) {
        setSuccessMsg("Memory recorded successfully");
        setNewMemTitle("");
        setNewMemContent("");
        fetchMemories(newMemType);
        fetchStats();
      } else {
        const err = await res.json();
        setErrorMsg(err.detail || "Failed to record memory");
      }
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to record memory");
    } finally {
      setSavingMemory(false);
    }
  };

  // Trigger manual consolidation
  const handleConsolidate = async () => {
    setLoading(true);
    try {
      const res = await fetch("/api/v1/memory/consolidate", { method: "POST" });
      if (res.ok) {
        const data = await res.json();
        setSuccessMsg(
          `Consolidation complete: ${data.archived_count} expired archived, ${data.merged_count} merged, ${data.lessons_synthesized} lessons synthesized`
        );
        fetchStats();
        fetchMemories();
      }
    } catch (err: any) {
      setErrorMsg("Consolidation failed");
    } finally {
      setLoading(false);
    }
  };

  // Rebuild vector index
  const handleRebuildIndex = async () => {
    setLoading(true);
    try {
      const res = await fetch("/api/v1/memory/rebuild-index", { method: "POST" });
      if (res.ok) {
        const data = await res.json();
        setSuccessMsg(`Vector index rebuilt: ${data.memories_indexed} memories and ${data.chunks_indexed} document chunks`);
        fetchStats();
      }
    } catch (err: any) {
      setErrorMsg("Rebuild failed");
    } finally {
      setLoading(false);
    }
  };

  // Delete memory
  const handleDelete = async (id: string) => {
    if (!confirm("Are you sure you want to permanently delete this memory?")) return;
    try {
      const res = await fetch(`/api/v1/memory/${id}?hard=true`, { method: "DELETE" });
      if (res.ok) {
        setSuccessMsg("Memory deleted");
        fetchMemories();
        fetchStats();
      }
    } catch (err: any) {
      setErrorMsg("Delete failed");
    }
  };

  const getSensitivityBadge = (sens: string) => {
    switch (sens) {
      case "RESTRICTED":
        return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-950 text-rose-300 border border-rose-800 flex items-center gap-1"><Lock className="w-2.5 h-2.5" /> RESTRICTED</span>;
      case "CONFIDENTIAL":
        return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-950 text-amber-300 border border-amber-800 flex items-center gap-1"><Shield className="w-2.5 h-2.5" /> CONFIDENTIAL</span>;
      case "INTERNAL":
        return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-blue-950 text-blue-300 border border-blue-800">INTERNAL</span>;
      case "PUBLIC":
      default:
        return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-950 text-emerald-300 border border-emerald-800">PUBLIC</span>;
    }
  };

  const getVerificationBadge = (st: string) => {
    switch (st) {
      case "VERIFIED":
        return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-950 text-emerald-400 border border-emerald-800 flex items-center gap-1"><CheckCircle2 className="w-2.5 h-2.5" /> VERIFIED</span>;
      case "CONTRADICTED":
        return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-950 text-rose-400 border border-rose-800 flex items-center gap-1"><AlertTriangle className="w-2.5 h-2.5" /> CONTRADICTED</span>;
      case "UNVERIFIED":
      default:
        return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-gray-800 text-gray-300 border border-gray-700">UNVERIFIED</span>;
    }
  };

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="bg-surface-850 border border-surface-800 rounded-xl p-6 shadow-xl relative overflow-hidden">
        <div className="absolute top-0 right-0 w-96 h-96 bg-brand-500/5 rounded-full blur-3xl -z-10" />
        <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-xl bg-gradient-to-tr from-cyan-600 to-brand-500 flex items-center justify-center shadow-lg shadow-brand-500/20">
              <Brain className="w-6 h-6 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl font-bold text-white tracking-wide">ULTRON Persistent Memory & Knowledge</h1>
                <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-950 text-emerald-400 border border-emerald-800">
                  STAGE 8 ACTIVE
                </span>
              </div>
              <p className="text-xs text-gray-400 mt-1">
                6 Interconnected Memory Classes • Hybrid Vector/Lexical RAG • Grounded Source Citations • Section 20 Gating
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={handleConsolidate}
              disabled={loading}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-surface-800 hover:bg-surface-750 text-gray-200 border border-surface-700 flex items-center gap-1.5 transition-all shadow-sm disabled:opacity-50"
              title="Consolidate duplicate records and archive expired memories"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
              Consolidate
            </button>
            <button
              onClick={handleRebuildIndex}
              disabled={loading}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-brand-600 hover:bg-brand-500 text-white flex items-center gap-1.5 transition-all shadow-sm disabled:opacity-50"
              title="Rebuild 256-d vector index from canonical SQLite records"
            >
              <Database className="w-3.5 h-3.5" />
              Rebuild Index
            </button>
          </div>
        </div>

        {/* Notifications */}
        {errorMsg && (
          <div className="mt-4 p-3 rounded-lg bg-rose-950/60 border border-rose-800/80 text-rose-300 text-xs flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-rose-400 shrink-0" />
              <span>{errorMsg}</span>
            </div>
            <button onClick={() => setErrorMsg(null)} className="text-rose-400 hover:text-white text-xs">Dismiss</button>
          </div>
        )}
        {successMsg && (
          <div className="mt-4 p-3 rounded-lg bg-emerald-950/60 border border-emerald-800/80 text-emerald-300 text-xs flex items-center justify-between">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
              <span>{successMsg}</span>
            </div>
            <button onClick={() => setSuccessMsg(null)} className="text-emerald-400 hover:text-white text-xs">Dismiss</button>
          </div>
        )}

        {/* Navigation Tabs */}
        <div className="flex items-center gap-1 mt-6 border-b border-surface-800 overflow-x-auto">
          {[
            { id: "overview", label: "Overview", icon: Activity },
            { id: "user", label: "User Memory", icon: Shield },
            { id: "project", label: "Project Memory", icon: Layers },
            { id: "episodic", label: "Episodic Memory", icon: History },
            { id: "knowledge", label: "Knowledge & RAG", icon: BookOpen },
            { id: "explorer", label: "Memory Explorer", icon: Search },
            { id: "governance", label: "Governance & Audit", icon: ShieldCheckIcon },
          ].map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as TabId)}
                className={`flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition-all whitespace-nowrap ${
                  active
                    ? "border-brand-500 text-brand-400 bg-brand-500/5"
                    : "border-transparent text-gray-400 hover:text-gray-200 hover:bg-surface-800/50"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Tab 1: Overview */}
      {activeTab === "overview" && (
        <div className="space-y-6">
          {/* Key Metrics Grid */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-surface-850 border border-surface-800 rounded-xl p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs text-gray-400">Total Memories</span>
                <Brain className="w-4 h-4 text-brand-400" />
              </div>
              <p className="text-2xl font-bold text-white mt-2">{stats?.total_memories ?? 0}</p>
              <div className="flex items-center gap-2 mt-2 text-[11px] text-emerald-400">
                <CheckCircle2 className="w-3 h-3" />
                <span>{stats?.active_memories ?? 0} active records</span>
              </div>
            </div>

            <div className="bg-surface-850 border border-surface-800 rounded-xl p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs text-gray-400">RAG Document Chunks</span>
                <FileText className="w-4 h-4 text-cyan-400" />
              </div>
              <p className="text-2xl font-bold text-white mt-2">{stats?.total_chunks ?? 0}</p>
              <div className="flex items-center gap-2 mt-2 text-[11px] text-gray-400">
                <span>Multi-format parsed</span>
              </div>
            </div>

            <div className="bg-surface-850 border border-surface-800 rounded-xl p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs text-gray-400">Vector Index Size</span>
                <Cpu className="w-4 h-4 text-purple-400" />
              </div>
              <p className="text-2xl font-bold text-white mt-2">{stats?.vector_index_size ?? 0}</p>
              <div className="flex items-center gap-2 mt-2 text-[11px] text-purple-300">
                <span>{stats?.embedding_dimension ?? 256}-dim L2-normalized</span>
              </div>
            </div>

            <div className="bg-surface-850 border border-surface-800 rounded-xl p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs text-gray-400">Archived / Expired</span>
                <Clock className="w-4 h-4 text-amber-400" />
              </div>
              <p className="text-2xl font-bold text-white mt-2">{stats?.archived_memories ?? 0}</p>
              <div className="flex items-center gap-2 mt-2 text-[11px] text-amber-300">
                <span>Retention enforced</span>
              </div>
            </div>
          </div>

          {/* Breakdown by Category and Sensitivity */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 shadow-sm">
              <h3 className="text-sm font-bold text-white mb-3 flex items-center gap-2">
                <Layers className="w-4 h-4 text-brand-400" />
                Distribution by Memory Category
              </h3>
              <div className="space-y-2.5">
                {[
                  { key: "USER", label: "User Memory (Preferences & Rules)", color: "bg-blue-500" },
                  { key: "PROJECT", label: "Project Memory (Architecture & Tech)", color: "bg-cyan-500" },
                  { key: "TASK", label: "Task Memory (State & Ledger)", color: "bg-emerald-500" },
                  { key: "EPISODIC", label: "Episodic Memory (Missions & Lessons)", color: "bg-purple-500" },
                  { key: "KNOWLEDGE", label: "Knowledge Memory (RAG Library)", color: "bg-amber-500" },
                  { key: "SKILL", label: "Skill Memory (Procedures & Tools)", color: "bg-rose-500" },
                ].map((cat) => {
                  const count = stats?.by_type?.[cat.key] || 0;
                  const total = stats?.total_memories || 1;
                  const pct = Math.round((count / total) * 100);
                  return (
                    <div key={cat.key} className="space-y-1">
                      <div className="flex justify-between text-xs">
                        <span className="text-gray-300 font-medium">{cat.label}</span>
                        <span className="text-gray-400">{count} ({pct}%)</span>
                      </div>
                      <div className="w-full bg-surface-800 h-2 rounded-full overflow-hidden">
                        <div className={`h-full ${cat.color} rounded-full transition-all duration-500`} style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 shadow-sm">
              <h3 className="text-sm font-bold text-white mb-3 flex items-center gap-2">
                <Shield className="w-4 h-4 text-brand-400" />
                Sensitivity Classification & Security Gating
              </h3>
              <div className="space-y-3">
                {[
                  { level: "RESTRICTED", desc: "Explicit owner consent required; never leaked to specialist agents", color: "text-rose-400 border-rose-800 bg-rose-950/40" },
                  { level: "CONFIDENTIAL", desc: "Restricted to authorized project contexts; sanitized before routing", color: "text-amber-400 border-amber-800 bg-amber-950/40" },
                  { level: "INTERNAL", desc: "Default enterprise scope; accessible to authenticated agents within project", color: "text-blue-400 border-blue-800 bg-blue-950/40" },
                  { level: "PUBLIC", desc: "Non-sensitive procedural documentation and open references", color: "text-emerald-400 border-emerald-800 bg-emerald-950/40" },
                ].map((s) => {
                  const count = stats?.by_sensitivity?.[s.level] || 0;
                  return (
                    <div key={s.level} className={`p-3 rounded-lg border ${s.color}`}>
                      <div className="flex justify-between items-center">
                        <span className="text-xs font-bold tracking-wide">{s.level}</span>
                        <span className="text-xs font-semibold px-2 py-0.5 rounded bg-surface-900">{count} records</span>
                      </div>
                      <p className="text-[11px] text-gray-400 mt-1">{s.desc}</p>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Tab 2: User Memory */}
      {activeTab === "user" && (
        <div className="space-y-6">
          <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 shadow-sm">
            <h3 className="text-sm font-bold text-white mb-2 flex items-center gap-2">
              <Shield className="w-4 h-4 text-brand-400" />
              Record User Preference or Rule
            </h3>
            <p className="text-xs text-gray-400 mb-4">
              All User memories are strictly isolated to the owner. Explicit consent is tracked and enforced.
            </p>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-3">
              <input
                type="text"
                placeholder="Title (e.g. Preferred Communication Tone)"
                value={newMemTitle}
                onChange={(e) => setNewMemTitle(e.target.value)}
                className="bg-surface-900 border border-surface-750 rounded-lg px-3 py-2 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-500"
              />
              <select
                value={newMemCategory}
                onChange={(e) => setNewMemCategory(e.target.value)}
                className="bg-surface-900 border border-surface-750 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-brand-500"
              >
                <option value="preference">Preference / Style</option>
                <option value="workflow">Recurring Workflow</option>
                <option value="rule">User-Defined Rule</option>
                <option value="environment">Authorized Environment</option>
                <option value="profile">Personal Identity Note</option>
              </select>
              <select
                value={newMemSensitivity}
                onChange={(e) => setNewMemSensitivity(e.target.value)}
                className="bg-surface-900 border border-surface-750 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-brand-500"
              >
                <option value="INTERNAL">INTERNAL (Default)</option>
                <option value="CONFIDENTIAL">CONFIDENTIAL</option>
                <option value="RESTRICTED">RESTRICTED (Explicit Consent)</option>
                <option value="PUBLIC">PUBLIC</option>
              </select>
            </div>
            <textarea
              placeholder="Content details (e.g. Always generate strict TypeScript and avoid using 'any'...)"
              value={newMemContent}
              onChange={(e) => setNewMemContent(e.target.value)}
              rows={3}
              className="w-full bg-surface-900 border border-surface-750 rounded-lg p-3 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-500 mb-3"
            />
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2 text-xs text-gray-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={newMemConsent}
                  onChange={(e) => setNewMemConsent(e.target.checked)}
                  className="rounded border-surface-700 bg-surface-900 text-brand-500 focus:ring-brand-500"
                />
                <span>Owner Consent Verified</span>
              </label>
              <button
                onClick={handleSaveMemory}
                disabled={savingMemory}
                className="px-4 py-2 bg-brand-600 hover:bg-brand-500 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 shadow-sm disabled:opacity-50"
              >
                <Plus className="w-3.5 h-3.5" />
                {savingMemory ? "Saving..." : "Save User Memory"}
              </button>
            </div>
          </div>

          {/* User Memories List */}
          <div className="space-y-3">
            <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider">Active User Memories</h3>
            {memories.length === 0 ? (
              <div className="bg-surface-850 border border-surface-800 rounded-xl p-8 text-center text-gray-500 text-xs">
                No user memories recorded yet. Use the form above to add preferences or rules.
              </div>
            ) : (
              memories.map((m) => (
                <div key={m.id} className="bg-surface-850 border border-surface-800 rounded-xl p-4 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
                  <div className="space-y-1.5 flex-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <h4 className="text-sm font-bold text-white">{m.title}</h4>
                      {getSensitivityBadge(m.sensitivity)}
                      <span className="px-2 py-0.5 rounded text-[10px] bg-surface-800 text-gray-300 border border-surface-700">
                        {m.category}
                      </span>
                      {m.owner_isolated && (
                        <span className="px-2 py-0.5 rounded text-[10px] bg-purple-950 text-purple-300 border border-purple-800">
                          Owner Isolated
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-gray-300 font-mono bg-surface-900/60 p-2 rounded border border-surface-800">
                      {m.content}
                    </p>
                    <div className="flex items-center gap-4 text-[10px] text-gray-500">
                      <span>Created: {new Date(m.created_at).toLocaleString()}</span>
                      <span>Accesses: {m.access_count}</span>
                    </div>
                  </div>
                  <button
                    onClick={() => handleDelete(m.id)}
                    className="p-2 text-gray-500 hover:text-rose-400 transition-colors"
                    title="Delete Memory"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Tab 3: Project Memory */}
      {activeTab === "project" && (
        <div className="space-y-6">
          <div className="bg-surface-850 border border-surface-800 rounded-xl p-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-white">Project Knowledge & Architecture</h3>
              <p className="text-xs text-gray-400 mt-1">Tracks tech stacks, architectural components, dependencies, and decisions.</p>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs text-gray-400">Scope:</span>
              <span className="px-2.5 py-1 rounded bg-brand-500/10 text-brand-400 border border-brand-500/30 text-xs font-mono font-bold">
                ultron (Root Project)
              </span>
            </div>
          </div>

          <div className="space-y-3">
            {memories.length === 0 ? (
              <div className="bg-surface-850 border border-surface-800 rounded-xl p-8 text-center text-gray-500 text-xs">
                No project architectural memories found for this scope.
              </div>
            ) : (
              memories.map((m) => (
                <div key={m.id} className="bg-surface-850 border border-surface-800 rounded-xl p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Layers className="w-4 h-4 text-cyan-400" />
                      <h4 className="text-sm font-bold text-white">{m.title}</h4>
                      <span className="px-2 py-0.5 rounded text-[10px] bg-cyan-950 text-cyan-300 border border-cyan-800">
                        {m.category}
                      </span>
                    </div>
                    {getVerificationBadge(m.verification_status)}
                  </div>
                  <p className="text-xs text-gray-300 bg-surface-900/60 p-2.5 rounded border border-surface-800">
                    {m.content}
                  </p>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Tab 4: Episodic Memory */}
      {activeTab === "episodic" && (
        <div className="space-y-6">
          <div className="bg-surface-850 border border-surface-800 rounded-xl p-4">
            <h3 className="text-sm font-bold text-white">Past Missions, Solutions & Lessons Learned</h3>
            <p className="text-xs text-gray-400 mt-1">
              Records what actually happened during mission execution to guide future planning and recovery.
            </p>
          </div>

          <div className="space-y-3">
            {memories.length === 0 ? (
              <div className="bg-surface-850 border border-surface-800 rounded-xl p-8 text-center text-gray-500 text-xs">
                No episodic mission memories recorded yet.
              </div>
            ) : (
              memories.map((m) => (
                <div key={m.id} className="bg-surface-850 border border-surface-800 rounded-xl p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <History className="w-4 h-4 text-purple-400" />
                      <h4 className="text-sm font-bold text-white">{m.title}</h4>
                      <span className="px-2 py-0.5 rounded text-[10px] bg-purple-950 text-purple-300 border border-purple-800">
                        Mission ID: {m.mission_id || "general"}
                      </span>
                    </div>
                    {getVerificationBadge(m.verification_status)}
                  </div>
                  <p className="text-xs text-gray-300 bg-surface-900/60 p-2.5 rounded border border-surface-800">
                    {m.content}
                  </p>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Tab 5: Knowledge & Grounded RAG */}
      {activeTab === "knowledge" && (
        <div className="space-y-6">
          {/* Document Ingestion Card */}
          <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 shadow-sm space-y-4">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Upload className="w-4 h-4 text-cyan-400" />
              Ingest Document into Grounded RAG Library
            </h3>
            <p className="text-xs text-gray-400">
              Parses markdown, plain text, CSV, JSON, code, PDF, and DOCX. Automatically chunks, embeds into 256-d vectors, and disarms prompt injections.
            </p>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <input
                type="text"
                placeholder="Document Title (e.g. system_architecture.md)"
                value={docName}
                onChange={(e) => setDocName(e.target.value)}
                className="bg-surface-900 border border-surface-750 rounded-lg px-3 py-2 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-500"
              />
              <select
                value={docType}
                onChange={(e) => setDocType(e.target.value)}
                className="bg-surface-900 border border-surface-750 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-brand-500"
              >
                <option value="MARKDOWN">Markdown (.md)</option>
                <option value="TXT">Plain Text (.txt)</option>
                <option value="JSON">JSON (.json)</option>
                <option value="CSV">CSV (.csv)</option>
                <option value="CODE">Source Code (.py, .ts, etc.)</option>
              </select>
              <input
                type="text"
                placeholder="Project Scope (default: ultron)"
                value={docProject}
                onChange={(e) => setDocProject(e.target.value)}
                className="bg-surface-900 border border-surface-750 rounded-lg px-3 py-2 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-500"
              />
            </div>
            <textarea
              placeholder="Paste raw document content here..."
              value={docContent}
              onChange={(e) => setDocContent(e.target.value)}
              rows={4}
              className="w-full bg-surface-900 border border-surface-750 rounded-lg p-3 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-500 font-mono"
            />
            <div className="flex justify-end">
              <button
                onClick={handleIngestDocument}
                disabled={ingesting}
                className="px-4 py-2 bg-cyan-600 hover:bg-cyan-500 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 shadow-sm disabled:opacity-50"
              >
                <FileCheck className="w-3.5 h-3.5" />
                {ingesting ? "Ingesting & Chunking..." : "Ingest Document"}
              </button>
            </div>
          </div>

          {/* Grounded Query Tester */}
          <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 shadow-sm space-y-4">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Search className="w-4 h-4 text-brand-400" />
              Grounded Query & Citation Assembly
            </h3>
            <p className="text-xs text-gray-400">
              Retrieves top relevant chunks and verifies exact citations. Refuses to hallucinate when evidence is insufficient.
            </p>
            <div className="flex items-center gap-2">
              <input
                type="text"
                placeholder="Enter query to retrieve grounded context..."
                value={ragQuery}
                onChange={(e) => setRagQuery(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleRagQuery()}
                className="flex-1 bg-surface-900 border border-surface-750 rounded-lg px-3 py-2 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-500"
              />
              <button
                onClick={handleRagQuery}
                disabled={queryingRag}
                className="px-4 py-2 bg-brand-600 hover:bg-brand-500 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 shadow-sm disabled:opacity-50"
              >
                <Search className="w-3.5 h-3.5" />
                {queryingRag ? "Retrieving..." : "Query"}
              </button>
            </div>

            {ragContext && (
              <div className="space-y-3 pt-2">
                <div className="bg-surface-900 border border-surface-800 rounded-lg p-3">
                  <h4 className="text-xs font-bold text-brand-400 uppercase tracking-wider mb-2">Assembled Grounded Context:</h4>
                  <pre className="text-xs text-gray-300 whitespace-pre-wrap font-mono leading-relaxed">
                    {ragContext}
                  </pre>
                </div>
                {ragCitations.length > 0 && (
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-xs font-semibold text-gray-400">Verified Citations:</span>
                    {ragCitations.map((cit, idx) => (
                      <span key={idx} className="px-2 py-0.5 rounded text-[10px] font-mono bg-cyan-950 text-cyan-300 border border-cyan-800">
                        {cit}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Tab 6: Explorer / Hybrid Search */}
      {activeTab === "explorer" && (
        <div className="space-y-6">
          <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 shadow-sm space-y-4">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Search className="w-4 h-4 text-brand-400" />
              Hybrid Vector & Lexical Memory Search
            </h3>
            <p className="text-xs text-gray-400">
              Combines cosine similarity of 256-d embeddings with lexical token matching and importance weight boosts.
            </p>
            <div className="flex flex-col md:flex-row items-center gap-3">
              <input
                type="text"
                placeholder="Search across all memory systems..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleSearch()}
                className="flex-1 w-full bg-surface-900 border border-surface-750 rounded-lg px-3 py-2 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-500"
              />
              <select
                value={searchTypeFilter}
                onChange={(e) => setSearchTypeFilter(e.target.value)}
                className="bg-surface-900 border border-surface-750 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-brand-500 w-full md:w-48"
              >
                <option value="ALL">All Categories</option>
                <option value="USER">User Only</option>
                <option value="PROJECT">Project Only</option>
                <option value="TASK">Task Only</option>
                <option value="EPISODIC">Episodic Only</option>
                <option value="KNOWLEDGE">Knowledge Only</option>
                <option value="SKILL">Skill Only</option>
              </select>
              <button
                onClick={handleSearch}
                disabled={searching}
                className="w-full md:w-auto px-5 py-2 bg-brand-600 hover:bg-brand-500 text-white rounded-lg text-xs font-semibold flex items-center justify-center gap-1.5 shadow-sm disabled:opacity-50"
              >
                <Search className="w-3.5 h-3.5" />
                {searching ? "Searching..." : "Search"}
              </button>
            </div>
          </div>

          {/* Search Results */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold text-gray-400 uppercase tracking-wider">
              Search Results ({searchResults.length})
            </h4>
            {searchResults.length === 0 ? (
              <div className="bg-surface-850 border border-surface-800 rounded-xl p-8 text-center text-gray-500 text-xs">
                {searching ? "Searching memory records..." : "Enter a search term above to explore indexed memories."}
              </div>
            ) : (
              searchResults.map((r) => (
                <div key={r.id} className="bg-surface-850 border border-surface-800 rounded-xl p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-brand-500/10 text-brand-400 border border-brand-500/30">
                        {r.memory_type}
                      </span>
                      <h5 className="text-sm font-bold text-white">{r.title}</h5>
                    </div>
                    {r.score !== undefined && (
                      <span className="text-xs font-mono font-bold text-emerald-400 bg-emerald-950/60 px-2 py-0.5 rounded border border-emerald-800">
                        Score: {r.score.toFixed(3)}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-gray-300 bg-surface-900/60 p-2.5 rounded border border-surface-800">
                    {r.content}
                  </p>
                  <div className="flex items-center gap-3 text-[10px] text-gray-500">
                    <span>Category: {r.category}</span>
                    <span>Sensitivity: {r.sensitivity}</span>
                    {r.project_id && <span>Project: {r.project_id}</span>}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Tab 7: Governance & Audit */}
      {activeTab === "governance" && (
        <div className="space-y-6">
          <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 shadow-sm">
            <h3 className="text-sm font-bold text-white mb-2 flex items-center gap-2">
              <ShieldCheckIcon className="w-4 h-4 text-brand-400" />
              Memory Policy Engine & Retention Controls
            </h3>
            <p className="text-xs text-gray-400 mb-4">
              Configured retention policies automatically schedule expiration and archival based on category.
            </p>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
              <div className="p-3 rounded-lg bg-surface-900 border border-surface-750">
                <span className="font-bold text-gray-300 block mb-1">User Memories</span>
                <span className="text-gray-400">Permanent until explicit deletion or updated consent</span>
              </div>
              <div className="p-3 rounded-lg bg-surface-900 border border-surface-750">
                <span className="font-bold text-gray-300 block mb-1">Task Memories</span>
                <span className="text-gray-400">30-day active retention; archived after mission closure</span>
              </div>
              <div className="p-3 rounded-lg bg-surface-900 border border-surface-750">
                <span className="font-bold text-gray-300 block mb-1">Episodic & Knowledge</span>
                <span className="text-gray-400">Permanent with versioned supersede relationships</span>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function ShieldCheckIcon(props: { className?: string }) {
  return (
    <svg
      className={props.className || "w-4 h-4"}
      fill="none"
      stroke="currentColor"
      viewBox="0 0 24 24"
    >
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={2}
        d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"
      />
    </svg>
  );
}
