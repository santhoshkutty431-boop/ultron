"use client";

import React, { useEffect, useState } from "react";
import {
  Cpu,
  RefreshCw,
  CheckCircle2,
  AlertTriangle,
  Layers,
  Sparkles,
  Shield,
  Activity,
  Sliders,
  Terminal,
  Play,
  Server,
  Cloud,
  Lock,
  DollarSign,
  Radio,
  FileCode,
  ArrowRight,
  Eye,
  Check,
  X,
} from "lucide-react";

type ModelTab = "providers" | "models" | "profiles" | "sandbox" | "usage";

interface ProviderItem {
  id: string;
  display_name: string;
  provider_type: string;
  base_url: string | null;
  credentials: Record<string, any>;
  is_enabled: boolean;
  health_status: string;
}

interface ModelItem {
  model_id: string;
  provider_id: string;
  display_name: string;
  is_enabled: boolean;
  is_local: boolean;
  context_window: number;
  modalities: string[];
  supports_tools: boolean;
  supports_structured: boolean;
  supports_streaming: boolean;
  supports_reasoning: boolean;
  pricing_prompt_1k: number;
  pricing_completion_1k: number;
  default_profiles: string[];
}

export default function ModelControlView() {
  const [activeTab, setActiveTab] = useState<ModelTab>("providers");
  const [providers, setProviders] = useState<ProviderItem[]>([]);
  const [models, setModels] = useState<ModelItem[]>([]);
  const [profiles, setProfiles] = useState<Record<string, any>>({});
  const [usageData, setUsageData] = useState<any>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [providerForm, setProviderForm] = useState({ provider_id: "", display_name: "", provider_type: "openai_compatible", base_url: "", api_key: "" });
  const [providerMessage, setProviderMessage] = useState("");
  const [discovered, setDiscovered] = useState<Record<string, any[]>>({});
  const [workingProvider, setWorkingProvider] = useState<string | null>(null);

  // Test connection state
  const [testingProvider, setTestingProvider] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<Record<string, any>>({});

  // Sandbox state
  const [sandboxPrompt, setSandboxPrompt] = useState<string>(
    "Analyze software defect and plan safe patch implementation"
  );
  const [sandboxProfile, setSandboxProfile] = useState<string>("REASONING");
  const [sandboxResult, setSandboxResult] = useState<any>(null);
  const [isGenerating, setIsGenerating] = useState<boolean>(false);

  const fetchData = async () => {
    setIsLoading(true);
    try {
      const [provRes, modRes, profRes, usageRes] = await Promise.all([
        fetch("/api/v1/models/providers"),
        fetch("/api/v1/models/models?include_disabled=true"),
        fetch("/api/v1/models/profiles"),
        fetch("/api/v1/models/usage?limit=15"),
      ]);
      if (provRes.ok) setProviders(await provRes.json());
      if (modRes.ok) setModels(await modRes.json());
      if (profRes.ok) setProfiles(await profRes.json());
      if (usageRes.ok) setUsageData(await usageRes.json());
    } catch (err) {
      console.error("Failed to fetch model intelligence data:", err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleTestProvider = async (providerId: string) => {
    setTestingProvider(providerId);
    try {
      const res = await fetch(`/api/v1/models/providers/${providerId}/test`, {
        method: "POST",
      });
      const data = await res.json();
      setTestResult((prev) => ({ ...prev, [providerId]: data }));
    } catch (err) {
      setTestResult((prev) => ({
        ...prev,
        [providerId]: { status: "OFFLINE", message: "Failed to connect to local server" },
      }));
    } finally {
      setTestingProvider(null);
    }
  };

  const handleAddProvider = async (event: React.FormEvent) => {
    event.preventDefault();
    setProviderMessage("");
    const payload = { ...providerForm, base_url: providerForm.base_url || null, api_key: providerForm.api_key || null, is_enabled: true };
    try {
      const res = await fetch("/api/v1/models/providers", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Could not save provider");
      setProviderForm({ ...providerForm, api_key: "" });
      setProviderMessage("Provider saved. Testing the connection...");
      await fetchData();
      await handleTestProvider(payload.provider_id);
      await handleDiscoverModels(payload.provider_id);
    } catch (error) {
      setProviderMessage(error instanceof Error ? error.message : "Could not save provider");
    }
  };

  const handleDiscoverModels = async (providerId: string) => {
    setWorkingProvider(providerId);
    try {
      const res = await fetch(`/api/v1/models/discover?provider_id=${encodeURIComponent(providerId)}`, { method: "POST" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Model discovery failed");
      setDiscovered((prev) => ({ ...prev, [providerId]: data }));
      setProviderMessage(`${data.length} model${data.length === 1 ? "" : "s"} discovered. Register one below to use it.`);
    } catch (error) {
      setProviderMessage(error instanceof Error ? error.message : "Model discovery failed");
    } finally {
      setWorkingProvider(null);
    }
  };

  const handleRegisterModel = async (providerId: string, model: any) => {
    const payload = {
      model_id: model.id,
      provider_id: providerId,
      display_name: model.display_name || model.id,
      is_local: Boolean(model.is_local),
      context_window: model.context_window || 8192,
      modalities: ["text"],
      supports_tools: false,
      supports_structured: false,
      supports_streaming: true,
      supports_reasoning: false,
      default_profiles: ["FAST", "REASONING", "CODING"],
    };
    try {
      const res = await fetch("/api/v1/models/register", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Model registration failed");
      setProviderMessage(`Registered ${payload.display_name}. Check Routing Profiles to choose it for a task type.`);
      setActiveTab("models");
      await fetchData();
    } catch (error) {
      setProviderMessage(error instanceof Error ? error.message : "Model registration failed");
    }
  };

  const handleRunSandbox = async () => {
    if (!sandboxPrompt.trim()) return;
    setIsGenerating(true);
    setSandboxResult(null);
    try {
      const res = await fetch("/api/v1/models/generate-for-task", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          prompt: sandboxPrompt,
          task_profile: sandboxProfile,
          discover_tools: true,
          max_tokens: 4000,
        }),
      });
      const data = await res.json();
      setSandboxResult(data);
      // Refresh usage stats
      const uRes = await fetch("/api/v1/models/usage?limit=15");
      if (uRes.ok) setUsageData(await uRes.json());
    } catch (err) {
      console.error("Sandbox generation failed:", err);
    } finally {
      setIsGenerating(false);
    }
  };

  return (
    <div className="p-8 max-w-7xl mx-auto space-y-8 animate-fade-in text-gray-100">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-surface-800 pb-6">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
              <Cpu className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
                ULTRON Model Provider Layer
                <span className="text-xs px-2.5 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 font-semibold border border-indigo-500/30">
                  Stage 5 Universal Intelligence
                </span>
              </h1>
              <p className="text-sm text-gray-400 mt-0.5">
                Model-independent routing, local open-weight inference, cloud failover & circuit breakers.
              </p>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => setActiveTab("sandbox")}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-surface-800 hover:bg-surface-700 text-gray-200 text-sm font-medium border border-surface-700 transition"
          >
            <Play className="w-4 h-4 text-indigo-400" />
            Reasoning Sandbox
          </button>
          <button
            onClick={fetchData}
            disabled={isLoading}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium shadow-lg shadow-indigo-600/20 transition disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${isLoading ? "animate-spin" : ""}`} />
            Refresh Layer
          </button>
        </div>
      </div>

      {/* Top Stat Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 flex items-center justify-between">
          <div>
            <p className="text-xs uppercase tracking-wider text-gray-400 font-medium">Configured Providers</p>
            <h3 className="text-2xl font-bold text-white mt-1">{providers.length}</h3>
            <p className="text-xs text-indigo-400 mt-1">Local & Cloud Engines</p>
          </div>
          <div className="p-3 bg-indigo-500/10 rounded-lg text-indigo-400">
            <Server className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 flex items-center justify-between">
          <div>
            <p className="text-xs uppercase tracking-wider text-gray-400 font-medium">Registered Models</p>
            <h3 className="text-2xl font-bold text-emerald-400 mt-1">{models.length}</h3>
            <p className="text-xs text-gray-500 mt-1">
              {models.filter((m) => m.is_local).length} Local • {models.filter((m) => !m.is_local).length} Cloud
            </p>
          </div>
          <div className="p-3 bg-emerald-500/10 rounded-lg text-emerald-400">
            <Layers className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 flex items-center justify-between">
          <div>
            <p className="text-xs uppercase tracking-wider text-gray-400 font-medium">Routing Profiles</p>
            <h3 className="text-2xl font-bold text-purple-400 mt-1">{Object.keys(profiles).length}</h3>
            <p className="text-xs text-gray-500 mt-1">Dynamic Task Policies</p>
          </div>
          <div className="p-3 bg-purple-500/10 rounded-lg text-purple-400">
            <Sliders className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 flex items-center justify-between">
          <div>
            <p className="text-xs uppercase tracking-wider text-gray-400 font-medium">Resilience Engine</p>
            <h3 className="text-2xl font-bold text-white mt-1">Active</h3>
            <p className="text-xs text-emerald-400 mt-1">Circuit Breakers Closed</p>
          </div>
          <div className="p-3 bg-emerald-500/10 rounded-lg text-emerald-400">
            <Shield className="w-6 h-6" />
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-surface-800 gap-6">
        {[
          { id: "providers", label: "Providers & Endpoints", icon: Server },
          { id: "models", label: "Model Registry", icon: Layers },
          { id: "profiles", label: "Routing Profiles", icon: Sliders },
          { id: "sandbox", label: "Reasoning Sandbox", icon: Play },
          { id: "usage", label: "Usage & Cost", icon: Activity },
        ].map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as ModelTab)}
              className={`flex items-center gap-2 pb-3 text-sm font-medium border-b-2 transition ${
                isActive
                  ? "border-indigo-500 text-indigo-400"
                  : "border-transparent text-gray-400 hover:text-gray-200"
              }`}
            >
              <Icon className="w-4 h-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* TAB 1: PROVIDERS */}
      {activeTab === "providers" && (
        <div className="space-y-5">
          <form onSubmit={handleAddProvider} className="bg-surface-850 border border-indigo-500/20 rounded-xl p-5 space-y-4">
            <div>
              <h3 className="text-white font-semibold">Connect an AI provider</h3>
              <p className="text-xs text-gray-400 mt-1">Add a local server or provider account. API keys are sent to ULTRON and encrypted at rest. A real model provider is required for AI responses.</p>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-3">
              <input required pattern="[a-zA-Z0-9_-]+" placeholder="ID (e.g. ollama_local)" value={providerForm.provider_id} onChange={(e) => setProviderForm({ ...providerForm, provider_id: e.target.value })} className="rounded-lg bg-surface-900 border border-surface-700 p-2.5 text-sm text-white" />
              <input required placeholder="Display name" value={providerForm.display_name} onChange={(e) => setProviderForm({ ...providerForm, display_name: e.target.value })} className="rounded-lg bg-surface-900 border border-surface-700 p-2.5 text-sm text-white" />
              <select value={providerForm.provider_type} onChange={(e) => setProviderForm({ ...providerForm, provider_type: e.target.value })} className="rounded-lg bg-surface-900 border border-surface-700 p-2.5 text-sm text-white">
                <option value="openai_compatible">OpenAI compatible</option><option value="ollama">Ollama</option><option value="lm_studio">LM Studio</option><option value="gemini">Google Gemini</option><option value="anthropic">Anthropic</option>
              </select>
              <input placeholder="Base URL (local or compatible API)" value={providerForm.base_url} onChange={(e) => setProviderForm({ ...providerForm, base_url: e.target.value })} className="rounded-lg bg-surface-900 border border-surface-700 p-2.5 text-sm text-white" />
              <input type="password" autoComplete="new-password" placeholder="API key (cloud provider)" value={providerForm.api_key} onChange={(e) => setProviderForm({ ...providerForm, api_key: e.target.value })} className="rounded-lg bg-surface-900 border border-surface-700 p-2.5 text-sm text-white" />
            </div>
            <div className="flex items-center gap-3"><button disabled={workingProvider !== null} className="rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 px-4 py-2 text-sm font-medium text-white">Save, test, and discover models</button>{providerMessage && <span role="status" className="text-sm text-gray-300">{providerMessage}</span>}</div>
          </form>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {providers.map((p) => {
            const isLocal = p.provider_type.includes("local") || p.provider_type.includes("ollama") || p.provider_type.includes("lm_studio");
            const testInfo = testResult[p.id];
            return (
              <div
                key={p.id}
                className="bg-surface-850 border border-surface-800 rounded-xl p-5 flex flex-col justify-between hover:border-surface-700 transition"
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <div className="p-2.5 rounded-lg bg-surface-800 text-indigo-400 border border-surface-700">
                        {isLocal ? <Terminal className="w-5 h-5" /> : <Cloud className="w-5 h-5" />}
                      </div>
                      <div>
                        <h4 className="font-semibold text-white text-sm">{p.display_name}</h4>
                        <span className="text-[11px] text-gray-400 font-mono">{p.provider_type}</span>
                      </div>
                    </div>
                    <span
                      className={`text-[10px] uppercase font-bold px-2 py-0.5 rounded ${
                        p.is_enabled
                          ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                          : "bg-gray-800 text-gray-400"
                      }`}
                    >
                      {p.is_enabled ? "Enabled" : "Disabled"}
                    </span>
                  </div>

                  <div className="mt-4 space-y-2 text-xs text-gray-300">
                    <div className="flex justify-between py-1 border-b border-surface-800/60">
                      <span className="text-gray-500">Endpoint:</span>
                      <span className="font-mono text-gray-300 truncate max-w-[180px]">
                        {p.base_url || "Built-in SDK"}
                      </span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-surface-800/60">
                      <span className="text-gray-500">Credentials:</span>
                      <span className="font-mono text-emerald-400 flex items-center gap-1">
                        <Lock className="w-3 h-3" /> Encrypted at rest
                      </span>
                    </div>
                  </div>

                  {testInfo && (
                    <div
                      className={`mt-3 p-2.5 rounded-lg text-xs flex items-center gap-2 ${
                        testInfo.status === "HEALTHY"
                          ? "bg-emerald-500/10 text-emerald-300 border border-emerald-500/20"
                          : "bg-amber-500/10 text-amber-300 border border-amber-500/20"
                      }`}
                    >
                      {testInfo.status === "HEALTHY" ? (
                        <CheckCircle2 className="w-4 h-4 shrink-0" />
                      ) : (
                        <AlertTriangle className="w-4 h-4 shrink-0" />
                      )}
                      <span className="truncate">{testInfo.message}</span>
                    </div>
                  )}
                </div>

                {discovered[p.id]?.length > 0 && <div className="mt-4 space-y-2">{discovered[p.id].map((model) => <div key={model.id} className="flex items-center justify-between gap-2 rounded-lg bg-surface-900 p-2 text-xs"><span className="text-gray-200 truncate">{model.display_name || model.id}</span><button type="button" onClick={() => handleRegisterModel(p.id, model)} className="text-indigo-300 hover:text-white shrink-0">Register</button></div>)}</div>}
                <div className="mt-5 pt-4 border-t border-surface-800 flex items-center justify-between">
                  <button
                    onClick={() => handleTestProvider(p.id)}
                    disabled={testingProvider === p.id}
                    className="flex items-center gap-1.5 text-xs text-indigo-400 hover:text-indigo-300 font-medium transition disabled:opacity-50"
                  >
                    <Radio className={`w-3.5 h-3.5 ${testingProvider === p.id ? "animate-pulse text-indigo-300" : ""}`} />
                    {testingProvider === p.id ? "Testing..." : "Test Connection"}
                  </button>
                  <div className="flex items-center gap-3"><button type="button" onClick={() => handleDiscoverModels(p.id)} disabled={workingProvider === p.id} className="text-xs text-gray-300 hover:text-white">{workingProvider === p.id ? "Discovering..." : "Discover models"}</button><span className="text-[11px] text-gray-500 font-mono">{p.id}</span></div>
                </div>
              </div>
            );
          })}
          </div>
        </div>
      )}

      {/* TAB 2: MODEL REGISTRY */}
      {activeTab === "models" && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {models.map((m) => (
            <div
              key={m.model_id}
              className="bg-surface-850 border border-surface-800 rounded-xl p-5 flex flex-col justify-between hover:border-surface-700 transition"
            >
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <div className="p-2 rounded-lg bg-surface-800 text-purple-400 border border-surface-700">
                      {m.is_local ? <Terminal className="w-4 h-4" /> : <Cloud className="w-4 h-4" />}
                    </div>
                    <div>
                      <h4 className="font-semibold text-white text-sm">{m.display_name}</h4>
                      <span className="text-[11px] text-gray-400 font-mono">Provider: {m.provider_id}</span>
                    </div>
                  </div>
                  <span
                    className={`text-[10px] uppercase font-bold px-2 py-0.5 rounded ${
                      m.is_local
                        ? "bg-amber-500/10 text-amber-400 border border-amber-500/20"
                        : "bg-blue-500/10 text-blue-400 border border-blue-500/20"
                    }`}
                  >
                    {m.is_local ? "Local" : "Cloud"}
                  </span>
                </div>

                <div className="mt-4 space-y-1.5 text-xs text-gray-300">
                  <div className="flex justify-between py-1 border-b border-surface-800/60">
                    <span className="text-gray-500">Context Window:</span>
                    <span className="font-mono text-indigo-300">{m.context_window.toLocaleString()} tokens</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-surface-800/60">
                    <span className="text-gray-500">Modalities:</span>
                    <span className="capitalize text-gray-200">{m.modalities.join(", ")}</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-surface-800/60">
                    <span className="text-gray-500">Tools Support:</span>
                    <span className={m.supports_tools ? "text-emerald-400" : "text-gray-500"}>
                      {m.supports_tools ? "Declared" : "No"}
                    </span>
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap gap-1">
                  {m.default_profiles.map((p) => (
                    <span
                      key={p}
                      className="text-[10px] px-2 py-0.5 rounded bg-surface-800 text-gray-300 border border-surface-700"
                    >
                      {p}
                    </span>
                  ))}
                </div>
              </div>

              <div className="mt-4 pt-3 border-t border-surface-800 text-[11px] text-gray-400 font-mono">
                ID: {m.model_id}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* TAB 3: ROUTING PROFILES */}
      {activeTab === "profiles" && (
        <div className="space-y-4">
          <p className="text-xs text-gray-400">
            Task profiles are selection policies mapped to primary reasoning engines and automatic fallback chains.
          </p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {Object.entries(profiles).map(([profKey, profData]: [string, any]) => {
              const primary = profData.preferred_models[0] || "None";
              const fallbacks = profData.preferred_models.slice(1);
              return (
                <div key={profKey} className="bg-surface-850 border border-surface-800 rounded-xl p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="px-2.5 py-1 rounded-lg bg-indigo-500/20 text-indigo-300 font-mono text-xs font-bold border border-indigo-500/30">
                        {profKey}
                      </span>
                      <span className="text-xs text-gray-400">{profData.description}</span>
                    </div>
                  </div>

                  <div className="p-3 bg-surface-900 rounded-lg border border-surface-800 space-y-2">
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-gray-400">Primary Engine:</span>
                      <span className="font-semibold text-emerald-400 font-mono">{primary}</span>
                    </div>
                    {fallbacks.length > 0 && (
                      <div className="flex items-center justify-between text-xs border-t border-surface-800 pt-2">
                        <span className="text-gray-400">Fallback Cascade:</span>
                        <span className="font-mono text-gray-300 text-[11px]">{fallbacks.join(" → ")}</span>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* TAB 4: REASONING SANDBOX */}
      {activeTab === "sandbox" && (
        <div className="space-y-6">
          <div className="bg-surface-850 border border-surface-800 rounded-xl p-6 space-y-4">
            <h3 className="font-bold text-white text-base">Test Model Router & Resilient Execution</h3>
            <p className="text-xs text-gray-400">
              Submit a prompt to test dynamic model selection, Skill Handler integration, tool discovery via Connectors Hub, and automated failover.
            </p>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="md:col-span-2 space-y-1">
                <label className="text-xs text-gray-400 uppercase font-semibold">Test Prompt</label>
                <input
                  type="text"
                  value={sandboxPrompt}
                  onChange={(e) => setSandboxPrompt(e.target.value)}
                  className="w-full bg-surface-900 border border-surface-800 rounded-lg px-4 py-2 text-sm text-gray-100 focus:outline-none focus:border-indigo-500"
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs text-gray-400 uppercase font-semibold">Task Profile</label>
                <select
                  value={sandboxProfile}
                  onChange={(e) => setSandboxProfile(e.target.value)}
                  className="w-full bg-surface-900 border border-surface-800 rounded-lg px-3 py-2 text-sm text-gray-100 focus:outline-none focus:border-indigo-500"
                >
                  {Object.keys(profiles).map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="flex justify-end">
              <button
                onClick={handleRunSandbox}
                disabled={isGenerating}
                className="px-6 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition disabled:opacity-50 flex items-center gap-2 shadow-lg shadow-indigo-600/20"
              >
                {isGenerating ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
                Execute with ULTRON Gateway
              </button>
            </div>
          </div>

          {sandboxResult && (
            <div className="bg-surface-850 border border-surface-800 rounded-xl p-6 space-y-4 animate-fade-in">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-3 border-b border-surface-800 gap-2">
                <div className="flex items-center gap-3">
                  <span className="text-xs px-2.5 py-1 rounded bg-indigo-500/20 text-indigo-300 font-mono font-semibold">
                    Model: {sandboxResult.model_id}
                  </span>
                  <span className="text-xs px-2.5 py-1 rounded bg-surface-800 text-gray-300 font-mono">
                    Provider: {sandboxResult.provider_id}
                  </span>
                  {sandboxResult.is_fallback && (
                    <span className="text-xs px-2.5 py-1 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30">
                      Fallback Occurred
                    </span>
                  )}
                </div>
                <div className="text-xs text-gray-400 flex items-center gap-3 font-mono">
                  <span>Latency: {sandboxResult.latency_ms}ms</span>
                  <span>Tokens: {sandboxResult.usage?.total_tokens || 0}</span>
                </div>
              </div>

              {sandboxResult.routing_rationale && (
                <div className="p-3 bg-surface-900 rounded-lg border border-surface-800 text-xs text-gray-300">
                  <span className="text-gray-500 uppercase font-semibold block text-[10px] mb-1">
                    Router Selection Rationale
                  </span>
                  {sandboxResult.routing_rationale}
                </div>
              )}

              <div className="space-y-1">
                <span className="text-xs text-gray-400 uppercase font-semibold">Normalized Output</span>
                <pre className="p-4 bg-surface-950 rounded-xl border border-surface-800 text-xs text-gray-200 whitespace-pre-wrap font-mono leading-relaxed max-h-80 overflow-y-auto">
                  {sandboxResult.content}
                </pre>
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 5: USAGE & COST */}
      {activeTab === "usage" && usageData && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-surface-850 p-4 rounded-xl border border-surface-800">
              <span className="text-xs text-gray-400 uppercase">Total Model Requests</span>
              <h4 className="text-2xl font-bold text-white mt-1">{usageData.summary.total_requests}</h4>
            </div>
            <div className="bg-surface-850 p-4 rounded-xl border border-surface-800">
              <span className="text-xs text-gray-400 uppercase">Total Tokens Processed</span>
              <h4 className="text-2xl font-bold text-indigo-400 mt-1">
                {usageData.summary.total_tokens.toLocaleString()}
              </h4>
            </div>
            <div className="bg-surface-850 p-4 rounded-xl border border-surface-800">
              <span className="text-xs text-gray-400 uppercase">Estimated USD Spend</span>
              <h4 className="text-2xl font-bold text-emerald-400 mt-1">
                ${usageData.summary.total_cost_usd}
              </h4>
            </div>
            <div className="bg-surface-850 p-4 rounded-xl border border-surface-800">
              <span className="text-xs text-gray-400 uppercase">Fallback Recoveries</span>
              <h4 className="text-2xl font-bold text-amber-400 mt-1">
                {usageData.summary.fallback_requests}
              </h4>
            </div>
          </div>

          <div className="bg-surface-850 border border-surface-800 rounded-xl p-5 space-y-4">
            <h4 className="font-semibold text-white text-sm">Recent Model Requests Audit Log</h4>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-surface-800 text-gray-400">
                    <th className="pb-2">Model</th>
                    <th className="pb-2">Profile</th>
                    <th className="pb-2">Tokens</th>
                    <th className="pb-2">Latency</th>
                    <th className="pb-2">Cost</th>
                    <th className="pb-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-surface-800/60">
                  {usageData.recent_requests.map((r: any) => (
                    <tr key={r.id}>
                      <td className="py-2.5 font-mono text-white">{r.model_id}</td>
                      <td className="py-2.5 font-mono text-gray-400">{r.profile}</td>
                      <td className="py-2.5 font-mono text-gray-300">{r.total_tokens}</td>
                      <td className="py-2.5 font-mono text-gray-400">{r.latency_ms}ms</td>
                      <td className="py-2.5 font-mono text-emerald-400">${r.cost_usd}</td>
                      <td className="py-2.5">
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                            r.status === "SUCCESS"
                              ? "bg-emerald-500/10 text-emerald-400"
                              : "bg-red-500/10 text-red-400"
                          }`}
                        >
                          {r.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
