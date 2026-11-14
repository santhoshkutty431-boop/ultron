"use client";

import React, { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity, AlertTriangle, ArrowUp, AudioLines, Bot, Check, CircleHelp,
  FileText, Image as ImageIcon, LoaderCircle, Mic, MicOff, Paperclip,
  RefreshCw, Settings2, ShieldAlert, Sparkles, Square, Volume2, VolumeX, X, Zap,
} from "lucide-react";

type Mission = {
  mission_id?: string;
  title?: string;
  status?: string;
  progress?: number;
  can_stop?: boolean;
  requires_approval?: boolean;
  assigned_departments?: string[];
  required_skills?: string[];
  steps?: Array<{ name?: string; status?: string }>;
};
type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  text: string;
  timestamp: string;
  language?: string;
  imagePreview?: string;
  fileName?: string;
  missionPayload?: Mission;
  error?: boolean;
};
type ClusterNode = {
  node_id: string;
  node_name?: string;
  primary_model?: string;
  is_online?: boolean;
  recovered_requests?: number;
  cooldown_remaining_seconds?: number;
};
type LiveStatus = {
  operational_mode?: string;
  alert_level?: string;
  is_emergency_stopped?: boolean;
  active_reasoning_model?: string;
  hardware?: { cpu_percent?: number; ram_percent?: number; disk_percent?: number };
  subsystems?: {
    distributed_cluster?: { online_nodes?: number; total_nodes?: number; status?: string; total_requests?: number };
    missions?: { active_missions?: number; completed_missions?: number; failed_missions?: number };
    universal_access?: { online_devices?: number; devices_total?: number; services_total?: number };
    skill_kingdom?: { active_skills?: number; total_skills?: number };
  };
};

const stamp = () => new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
const numberOrDash = (value?: number | null) => typeof value === "number" ? Math.round(value) : "—";

export default function JarvisPrimaryInterface({ onOpenAdvanced }: { onOpenAdvanced: () => void }) {
  const [messages, setMessages] = useState<ChatMessage[]>([{
    id: "greeting",
    role: "assistant",
    text: "ULTRON is online. Tell me what you want done; I’ll show what I can execute, what needs approval, and what is only a plan.",
    timestamp: stamp(),
  }]);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [backendState, setBackendState] = useState<"checking" | "online" | "offline" | "auth">("checking");
  const [live, setLive] = useState<LiveStatus | null>(null);
  const [nodes, setNodes] = useState<ClusterNode[]>([]);
  const [clusterError, setClusterError] = useState("");
  const [emergencyStopped, setEmergencyStopped] = useState(false);
  const [mission, setMission] = useState<Mission | null>(null);
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [listening, setListening] = useState(false);
  const [voiceLanguage, setVoiceLanguage] = useState("en-US");
  const [voicePersona, setVoicePersona] = useState<"jarvis" | "ultron">("jarvis");
  const [voiceAutoSend, setVoiceAutoSend] = useState(false);
  const [availableVoices, setAvailableVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [selectedVoiceURI, setSelectedVoiceURI] = useState("");
  const [voiceStatus, setVoiceStatus] = useState("");
  const [notice, setNotice] = useState("");
  const [showVoiceSettings, setShowVoiceSettings] = useState(false);
  const [showTaskCard, setShowTaskCard] = useState(true);
  const [showNetworkPanel, setShowNetworkPanel] = useState(false);
  const [selectedImage, setSelectedImage] = useState<string | null>(null);
  const [selectedFile, setSelectedFile] = useState<{ name: string; base64: string } | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const recognitionRef = useRef<any>(null);
  const sessionId = useRef(`ultron_${Date.now().toString(36)}`);

  const refreshLiveStatus = useCallback(async () => {
    const [statusResult, clusterResult] = await Promise.allSettled([
      fetch("/api/v1/command-centre/status", { credentials: "include", cache: "no-store" }),
      fetch("/api/v1/command-centre/cluster/telemetry", { credentials: "include", cache: "no-store" }),
    ]);
    if (statusResult.status === "fulfilled") {
      const response = statusResult.value;
      if (response.status === 401 || response.status === 403) {
        setBackendState("auth");
      } else if (response.ok) {
        const data: LiveStatus = await response.json();
        setLive(data);
        setEmergencyStopped(Boolean(data.is_emergency_stopped));
        setBackendState("online");
      } else {
        setBackendState("offline");
      }
    } else {
      setBackendState("offline");
    }
    if (clusterResult.status === "fulfilled") {
      const response = clusterResult.value;
      if (response.ok) {
        const data = await response.json();
        setNodes(Array.isArray(data.nodes) ? data.nodes : []);
        setClusterError("");
      } else {
        setClusterError(response.status === 401 ? "Local API unavailable" : `Telemetry unavailable (${response.status})`);
      }
    } else {
      setClusterError("Could not reach cluster telemetry");
    }
  }, []);

  useEffect(() => {
    try {
      setVoiceLanguage(localStorage.getItem("ultron.voice.language") || "en-US");
      setVoicePersona(localStorage.getItem("ultron.voice.persona") === "ultron" ? "ultron" : "jarvis");
      setVoiceAutoSend(localStorage.getItem("ultron.voice.autoSend") === "true");
      setSelectedVoiceURI(localStorage.getItem("ultron.voice.voiceURI") || "");
    } catch { /* Voice preferences are optional. */ }
    if (!("speechSynthesis" in window)) return;
    const refreshVoices = () => setAvailableVoices(window.speechSynthesis.getVoices());
    refreshVoices();
    window.speechSynthesis.addEventListener("voiceschanged", refreshVoices);
    return () => window.speechSynthesis.removeEventListener("voiceschanged", refreshVoices);
  }, []);

  useEffect(() => { try { localStorage.setItem("ultron.voice.language", voiceLanguage); } catch { /* optional */ } }, [voiceLanguage]);
  useEffect(() => { try { localStorage.setItem("ultron.voice.persona", voicePersona); } catch { /* optional */ } }, [voicePersona]);
  useEffect(() => { try { localStorage.setItem("ultron.voice.autoSend", String(voiceAutoSend)); } catch { /* optional */ } }, [voiceAutoSend]);
  useEffect(() => { try { localStorage.setItem("ultron.voice.voiceURI", selectedVoiceURI); } catch { /* optional */ } }, [selectedVoiceURI]);

  useEffect(() => {
    void refreshLiveStatus();
    const timer = window.setInterval(() => void refreshLiveStatus(), 15000);
    return () => window.clearInterval(timer);
  }, [refreshLiveStatus]);

  useEffect(() => { messagesEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages, sending]);

  const speak = useCallback((text: string, language?: string) => {
    if (!voiceEnabled || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const requested = language === "ta" ? "ta-IN" : language === "tanglish" ? "en-IN" : voiceLanguage;
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = requested;
    const voice = availableVoices.find((item) => item.voiceURI === selectedVoiceURI && item.lang.toLowerCase().startsWith(requested.slice(0, 2).toLowerCase()))
      || availableVoices.find((item) => item.lang.toLowerCase() === requested.toLowerCase())
      || availableVoices.find((item) => item.lang.toLowerCase().startsWith(requested.slice(0, 2).toLowerCase()));
    if (voice) utterance.voice = voice;
    utterance.pitch = voicePersona === "ultron" ? 0.72 : 0.96;
    utterance.rate = voicePersona === "ultron" ? 0.92 : 1;
    utterance.onstart = () => setVoiceStatus(`Speaking · ${voice?.name || "system voice"}`);
    utterance.onend = () => setVoiceStatus("");
    utterance.onerror = () => setVoiceStatus("Speech playback failed. Check system audio and voice settings.");
    window.speechSynthesis.speak(utterance);
  }, [availableVoices, selectedVoiceURI, voiceEnabled, voiceLanguage, voicePersona]);

  const pushMessage = (message: ChatMessage) => setMessages((current) => [...current, message].slice(-80));

  const sendMessage = async (value = draft) => {
    const text = value.trim();
    if ((!text && !selectedImage && !selectedFile) || sending) return;
    const image = selectedImage;
    const file = selectedFile;
    pushMessage({ id: `user_${Date.now()}`, role: "user", text: text || "Please analyze the attached file.", timestamp: stamp(), imagePreview: image || undefined, fileName: file?.name });
    setDraft("");
    setSelectedImage(null);
    setSelectedFile(null);
    setNotice("");
    setSending(true);
    try {
      const response = await fetch("/api/v1/command-centre/chat", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text || "Analyze the attached file",
          session_id: sessionId.current,
          image_base64: image || undefined,
          file_name: file?.name,
          file_content_base64: file?.base64,
        }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Chat endpoint returned ${response.status}`);
      const reply = String(data.text || "ULTRON returned an empty response.");
      pushMessage({ id: `assistant_${Date.now()}`, role: "assistant", text: reply, timestamp: stamp(), language: data.language });
      if (data.mission_payload) setMission(data.mission_payload);
      if (data.is_emergency_stopped) setEmergencyStopped(true);
      speak(reply, data.language);
      void refreshLiveStatus();
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unknown backend error";
      pushMessage({ id: `error_${Date.now()}`, role: "assistant", text: `I couldn't complete that request: ${message}`, timestamp: stamp(), error: true });
    } finally {
      setSending(false);
      inputRef.current?.focus();
    }
  };

  const startListening = () => {
    const Recognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!Recognition) { setNotice("This browser does not expose speech recognition. Typing and speech playback remain available."); return; }
    if (listening) { recognitionRef.current?.stop(); setListening(false); return; }
    const recognition = new Recognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = voiceLanguage;
    recognition.onresult = (event: any) => {
      const transcript = String(event.results?.[0]?.[0]?.transcript || "").trim();
      setListening(false);
      if (!transcript) { setNotice("No speech was recognized. Try again or type your request."); return; }
      setDraft(transcript);
      if (voiceAutoSend) void sendMessage(transcript);
      else { setVoiceStatus("Transcript captured · review before sending"); inputRef.current?.focus(); }
    };
    recognition.onerror = (event: any) => {
      setListening(false);
      setNotice(event?.error === "not-allowed" ? "Microphone permission is blocked. Allow microphone access, then retry." : `Microphone error: ${event?.error || "unknown error"}`);
    };
    recognition.onend = () => setListening(false);
    recognitionRef.current = recognition;
    setNotice("");
    setListening(true);
    try { window.speechSynthesis?.cancel(); recognition.start(); }
    catch { setListening(false); setNotice("Microphone did not start. Try again."); }
  };

  const handleImage = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => setSelectedImage(String(reader.result || ""));
    reader.readAsDataURL(file);
    event.target.value = "";
  };
  const handleFile = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => setSelectedFile({ name: file.name, base64: String(reader.result || "") });
    reader.readAsDataURL(file);
    event.target.value = "";
  };

  const stopMission = async () => {
    if (!mission?.mission_id || !window.confirm("Stop this active mission?")) return;
    try {
      const response = await fetch("/api/v1/command-centre/stop-mission", {
        method: "POST", credentials: "include", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mission_id: mission.mission_id }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Stop request failed (${response.status})`);
      setMission((current) => current ? { ...current, status: "STOPPED" } : null);
      setNotice("Stop request accepted by ULTRON Core.");
      void refreshLiveStatus();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Mission stop failed."); }
  };

  const emergencyStop = async () => {
    if (!window.confirm("Emergency stop will halt ULTRON's action routing. Continue?")) return;
    try {
      const response = await fetch("/api/v1/command-centre/emergency-stop", {
        method: "POST", credentials: "include", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reason: "Owner initiated emergency stop from ULTRON console" }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Emergency stop failed (${response.status})`);
      setEmergencyStopped(true);
      setNotice("Emergency stop confirmed by ULTRON Core. Resume requires owner authorization.");
      void refreshLiveStatus();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Emergency stop failed."); }
  };

  const onlineCount = nodes.filter((node) => node.is_online).length;
  const nodeCount = nodes.length || live?.subsystems?.distributed_cluster?.total_nodes || 5;
  const liveLabel = backendState === "online" ? "Connected" : backendState === "checking" ? "Connecting" : "Unavailable";
  const healthTone = backendState === "online" && !emergencyStopped ? "good" : backendState === "checking" ? "warm" : "bad";
  const greetingSuggestions = useMemo(() => [
    { title: "System status", text: "Give me a live system and node status report." },
    { title: "Plan a task", text: "Plan a workflow to organize my files and explain the proposed steps." },
    { title: "Use my computer", text: "Check which desktop and browser tools are available to me." },
  ], []);

  return (
    <div className="ultron-console relative flex h-dvh min-h-[480px] w-full flex-col overflow-hidden bg-[#070a12] text-slate-100 selection:bg-cyan-400/30">
      <div className="ultron-grid absolute inset-0 pointer-events-none" />
      <div className="ultron-ambient ultron-ambient-a absolute pointer-events-none" />
      <div className="ultron-ambient ultron-ambient-b absolute pointer-events-none" />

      <header className="relative z-10 flex h-[76px] shrink-0 items-center justify-between border-b border-white/[0.07] bg-[#090d17]/75 px-5 backdrop-blur-2xl md:px-8 2xl:h-[92px] 2xl:px-12">
        <div className="flex min-w-0 items-center gap-3.5">
          <div className="ultron-logo-mark"><Zap className="h-5 w-5 fill-cyan-300/20" /></div>
          <div>
            <div className="flex items-center gap-2.5"><span className="text-[15px] font-semibold tracking-[0.24em] text-white">ULTRON</span><span className="rounded-full border border-cyan-300/15 bg-cyan-300/[0.06] px-2 py-0.5 text-[9px] font-mono tracking-widest text-cyan-100/60">PERSONAL SYSTEM</span></div>
            <div className="mt-1 text-[10px] tracking-[0.1em] text-slate-500">VOICE · AGENTS · CONNECTED TOOLS</div>
          </div>
        </div>
        <div className="hidden items-center gap-2 rounded-full border border-white/[0.07] bg-white/[0.025] px-3.5 py-2 sm:flex 2xl:px-5 2xl:py-2.5">
          <span className={`h-1.5 w-1.5 rounded-full ${healthTone === "good" ? "bg-emerald-400 shadow-[0_0_12px_#34d399]" : healthTone === "warm" ? "animate-pulse bg-amber-300" : "bg-rose-400"}`} />
          <span className="text-[10px] font-medium uppercase tracking-[0.16em] text-slate-300">Core {liveLabel}</span>
          <span className="mx-1 h-3 w-px bg-white/10" />
          <span className="font-mono text-[10px] text-slate-500">{live?.active_reasoning_model || "AI gateway"}</span>
        </div>
        <div className="flex items-center gap-2 md:gap-3">
          <button type="button" onClick={() => setVoiceEnabled((value) => !value)} className="console-icon-button" aria-label={voiceEnabled ? "Mute voice" : "Enable voice"} title={voiceEnabled ? "Voice replies on" : "Voice replies muted"}>{voiceEnabled ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}</button>
          <button type="button" onClick={() => void refreshLiveStatus()} className="console-icon-button" aria-label="Refresh system status" title="Refresh live status"><RefreshCw className="h-4 w-4" /></button>
          <button type="button" onClick={() => setShowNetworkPanel((value) => !value)} className="hidden items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.035] px-3 py-2 text-[9px] text-slate-300 transition hover:border-cyan-100/20 hover:text-cyan-100 md:flex"><Activity className="h-3 w-3" />Connections · {onlineCount}/{nodeCount}</button>
          <button type="button" onClick={onOpenAdvanced} className="hidden items-center gap-2 rounded-full border border-white/10 bg-white/[0.04] px-4 py-2.5 text-[11px] font-medium text-slate-200 transition hover:border-cyan-200/30 hover:bg-cyan-200/[0.07] sm:flex"><Settings2 className="h-3.5 w-3.5 text-cyan-200" /> Advanced</button>
          {!emergencyStopped ? <button type="button" onClick={() => void emergencyStop()} className="rounded-full border border-rose-300/20 bg-rose-400/[0.06] px-3.5 py-2 text-[10px] font-semibold uppercase tracking-[0.12em] text-rose-200 transition hover:bg-rose-400/15"><ShieldAlert className="mr-1.5 inline h-3.5 w-3.5" />Halt</button> : <span className="rounded-full border border-rose-300/30 bg-rose-400/10 px-3.5 py-2 text-[10px] font-bold uppercase tracking-widest text-rose-200">Halted</span>}
        </div>
      </header>

      <main className="ultron-live-main relative z-[1] min-h-0 flex-1 overflow-hidden">
        <div className="ultron-live-label absolute left-6 top-5 z-10 md:left-9 md:top-7 4k:left-14 4k:top-10">
          <div className="text-[9px] font-semibold uppercase tracking-[0.22em] text-cyan-100/50">Personal command interface</div>
          <div className="mt-1.5 text-[13px] font-light tracking-wide text-slate-300">{live?.operational_mode || "ULTRON · READY"}</div>
        </div>

        <div className="ultron-live-orb" role="img" aria-label={listening ? "ULTRON is listening" : sending ? "ULTRON is working" : "ULTRON system status"}>
          <div className="console-hero-glow" />
          <div className="console-orb-wrap">
            <div className={`console-orb console-orb-outer ${sending ? "is-working" : listening ? "is-listening" : ""}`} />
            <div className="console-orb console-orb-mid" />
            <div className={`console-orb console-orb-inner ${listening ? "is-listening" : ""}`} />
            <div className="console-orb-core"><span className="text-[8px] font-semibold tracking-[0.2em] text-cyan-50 4k:text-[10px]">U.L.T.R.O.N.</span></div>
            <span className="console-orb-satellite console-satellite-one" /><span className="console-orb-satellite console-satellite-two" />
          </div>
          <div className={`mt-3 text-center text-[8px] font-mono uppercase tracking-[0.23em] ${sending ? "text-cyan-100" : listening ? "text-rose-200" : "text-slate-600"}`}>{sending ? "working" : listening ? "listening" : emergencyStopped ? "halted" : "standing by"}</div>
          <button type="button" onClick={() => setShowNetworkPanel((value) => !value)} className="mt-3 flex items-center gap-1.5 rounded-full border border-white/[0.08] bg-black/20 px-2.5 py-1.5 text-[8px] font-mono text-slate-500 transition hover:border-cyan-100/20 hover:text-cyan-100"><span className={`h-1 w-1 rounded-full ${onlineCount > 0 ? "bg-emerald-300" : "bg-amber-300"}`} />{onlineCount}/{nodeCount} NODES · DETAILS</button>
        </div>

        {showTaskCard ? <section className="ultron-task-card console-panel" aria-label="Task results">
          <div className="mb-3 flex items-center justify-between border-b border-white/[0.07] pb-2.5">
            <div><div className="text-[9px] font-semibold uppercase tracking-[0.18em] text-slate-300">Task results</div><div className="mt-1 text-[8px] font-mono uppercase tracking-[0.12em] text-cyan-100/45">Live conversation · {messages.length} entries</div></div>
            <button type="button" onClick={() => setShowTaskCard(false)} className="rounded-md border border-white/[0.08] bg-white/[0.03] px-2 py-1 text-[8px] text-slate-400 transition hover:text-white">Hide</button>
          </div>
          {mission && <div className="mb-3 rounded-lg border border-cyan-100/10 bg-cyan-100/[0.035] p-2.5"><div className="flex items-center justify-between gap-2"><span className="truncate text-[10px] font-medium text-slate-200">{mission.title || "Latest task"}</span><span className="shrink-0 text-[8px] uppercase tracking-wider text-cyan-100/70">{mission.status || "RECORDED"}</span></div>{mission.progress != null && <div className="mt-2 h-1 overflow-hidden rounded-full bg-white/10"><div className="h-full rounded-full bg-cyan-200/70" style={{ width: `${Math.max(0, Math.min(100, mission.progress))}%` }} /></div>}{mission.requires_approval && <div className="mt-2 flex items-center gap-1 text-[8px] text-amber-200"><ShieldAlert className="h-3 w-3" /> Waiting for owner approval</div>}</div>}
          <div className="ultron-task-messages space-y-2.5 overflow-y-auto pr-1" aria-live="polite">
            {messages.slice(-5).map((message) => <div key={message.id} className="border-l border-cyan-100/15 pl-2.5"><div className="flex items-center gap-1.5 text-[7px] font-semibold uppercase tracking-[0.13em] text-slate-600"><span className={message.role === "user" ? "text-indigo-200/70" : message.error ? "text-rose-200/70" : "text-cyan-100/70"}>{message.role === "user" ? "You" : message.error ? "Issue" : "ULTRON"}</span><span>·</span><span>{message.timestamp}</span></div><p className="mt-1 line-clamp-3 whitespace-pre-wrap text-[9px] leading-[1.55] text-slate-300/80">{message.text}</p>{message.fileName && <div className="mt-1 text-[8px] text-cyan-100/60">Attachment · {message.fileName}</div>}</div>)}
            {sending && <div className="flex items-center gap-2 py-1 text-[9px] text-cyan-100/70"><LoaderCircle className="h-3 w-3 animate-spin" />Working through the request…</div>}
          </div>
          {mission?.steps?.length ? <div className="mt-3 border-t border-white/[0.06] pt-2.5">{mission.steps.slice(0, 5).map((step, index) => <div key={`${step.name}_${index}`} className="flex items-center gap-1.5 py-0.5 text-[8px] text-slate-500"><span className={`h-1 w-1 rounded-full ${step.status === "COMPLETED" ? "bg-emerald-300" : step.status === "IN_PROGRESS" ? "animate-pulse bg-cyan-200" : "bg-slate-700"}`} />{step.name || step.status || "Task step"}</div>)}</div> : null}
          {mission?.can_stop && mission.status !== "COMPLETED" && <button type="button" onClick={() => void stopMission()} className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-lg border border-rose-200/15 bg-rose-200/[0.04] py-2 text-[8px] text-rose-100"><Square className="h-2.5 w-2.5" />Stop mission</button>}
        </section> : <button type="button" onClick={() => setShowTaskCard(true)} className="ultron-task-restore console-panel"><Activity className="h-3 w-3 text-cyan-100" />Task results</button>}

        {showNetworkPanel && <section className="ultron-network-panel console-panel" aria-label="Live system connections">
          <div className="mb-3 flex items-center justify-between border-b border-white/[0.07] pb-2.5"><div className="text-[9px] font-semibold uppercase tracking-[0.17em] text-slate-300">Live connections</div><button type="button" onClick={() => void refreshLiveStatus()} className="rounded-md p-1.5 text-slate-500 hover:text-cyan-100" aria-label="Refresh connections"><RefreshCw className="h-3 w-3" /></button></div>
          <div className="mb-3 grid grid-cols-2 gap-2"><MetricTile label="CPU" value={live?.hardware?.cpu_percent} unit="%" /><MetricTile label="RAM" value={live?.hardware?.ram_percent} unit="%" /></div>
          <div className="mb-2 flex items-center justify-between text-[8px] uppercase tracking-[0.1em] text-slate-500"><span>InstaBox nodes</span><span className="text-slate-300">{onlineCount}/{nodeCount} online</span></div>
          <div className="max-h-[32vh] space-y-1.5 overflow-y-auto">{nodes.map((node) => <NodeRow key={node.node_id} node={node} />)}{!nodes.length && <div className="py-3 text-[9px] text-slate-500">{clusterError || "Checking live node status…"}</div>}</div>
          <div className="mt-3 space-y-2 border-t border-white/[0.06] pt-3 text-[8px]"><ConnectionRow label="Backend API" value={backendState === "online" ? "Connected" : backendState === "auth" ? "Unavailable" : backendState} ok={backendState === "online"} /><ConnectionRow label="Model gateway" value={onlineCount ? `${onlineCount} of ${nodeCount} nodes` : clusterError || "Checking"} ok={onlineCount > 0} /><ConnectionRow label="Guardian safety" value={emergencyStopped ? "Halted" : "Approval gates active"} ok={!emergencyStopped} /><ConnectionRow label="Active tasks" value={String(live?.subsystems?.missions?.active_missions ?? "—")} ok /></div>
        </section>}

        <div className="ultron-live-dock">
          {messages.length === 1 && <div className="mb-2 flex flex-wrap justify-center gap-1.5">{greetingSuggestions.map((suggestion) => <button key={suggestion.title} type="button" onClick={() => void sendMessage(suggestion.text)} className="rounded-full border border-white/[0.07] bg-[#0c111b]/70 px-3 py-1.5 text-[8px] text-slate-400 backdrop-blur-xl transition hover:border-cyan-100/20 hover:text-cyan-100">{suggestion.title}</button>)}</div>}
          {showVoiceSettings && <div className="console-panel mb-2 grid grid-cols-2 gap-2 p-3 sm:grid-cols-4">
            <label className="console-setting">Language<select value={voiceLanguage} onChange={(event) => setVoiceLanguage(event.target.value)}><option value="en-US">English · US</option><option value="en-IN">English · India</option><option value="ta-IN">Tamil</option></select></label>
            <label className="console-setting">Persona<select value={voicePersona} onChange={(event) => setVoicePersona(event.target.value as "jarvis" | "ultron")}><option value="jarvis">JARVIS · composed</option><option value="ultron">ULTRON · lower tone</option></select></label>
            <label className="console-setting">System voice<select value={selectedVoiceURI} onChange={(event) => setSelectedVoiceURI(event.target.value)}><option value="">Automatic</option>{availableVoices.map((voice) => <option key={voice.voiceURI} value={voice.voiceURI}>{voice.name} ({voice.lang})</option>)}</select></label>
            <div className="flex items-end gap-1.5"><button type="button" onClick={() => speak(voicePersona === "ultron" ? "ULTRON online. I am listening." : "JARVIS voice system is ready.")} className="console-small-action"><Volume2 className="mr-1 inline h-3 w-3" />Test</button><button type="button" aria-pressed={voiceAutoSend} onClick={() => setVoiceAutoSend((value) => !value)} className="console-small-action">{voiceAutoSend ? "Auto-send" : "Review first"}</button></div>
          </div>}
          {(selectedImage || selectedFile) && <div className="mb-2 flex items-center gap-2">{selectedImage && <div className="relative rounded-lg border border-white/10 p-1"><img src={selectedImage} alt="Selected image" className="h-10 w-10 rounded-md object-cover" /><button type="button" onClick={() => setSelectedImage(null)} className="absolute -right-1.5 -top-1.5 rounded-full bg-slate-800 p-1" aria-label="Remove image"><X className="h-2.5 w-2.5" /></button></div>}{selectedFile && <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-black/30 px-2.5 py-2 text-[8px] text-slate-300"><FileText className="h-3 w-3 text-cyan-100" />{selectedFile.name}<button type="button" onClick={() => setSelectedFile(null)} aria-label="Remove file"><X className="h-3 w-3" /></button></div>}</div>}
          <form onSubmit={(event: FormEvent) => { event.preventDefault(); void sendMessage(); }} className="console-composer flex items-center gap-1.5 rounded-full p-1.5 md:gap-2 md:p-2">
            <button type="button" onClick={() => imageInputRef.current?.click()} className="console-dock-button" aria-label="Attach image" title="Attach image"><ImageIcon className="h-3.5 w-3.5" /></button><input ref={imageInputRef} type="file" accept="image/*" className="hidden" onChange={handleImage} />
            <button type="button" onClick={() => fileInputRef.current?.click()} className="console-dock-button hidden sm:inline-flex" aria-label="Attach file" title="Attach file"><Paperclip className="h-3.5 w-3.5" /></button><input ref={fileInputRef} type="file" accept=".txt,.md,.json,.csv,.pdf,.py,.js,.ts,.tsx,.html,.css" className="hidden" onChange={handleFile} />
            <textarea ref={inputRef} value={draft} onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void sendMessage(); } }} rows={1} placeholder={listening ? "Listening…" : "Ask ULTRON…"} className="min-h-[38px] max-h-24 min-w-0 flex-1 resize-y bg-transparent px-2 py-2.5 text-[11px] leading-relaxed text-white outline-none placeholder:text-slate-600 md:text-[12px] 4k:min-h-[44px] 4k:text-[14px]" aria-label="Message ULTRON" />
            <button type="button" onClick={() => setShowVoiceSettings((value) => !value)} className={`console-dock-button hidden sm:inline-flex ${showVoiceSettings ? "text-cyan-100" : ""}`} aria-label="Voice preferences" title="Voice preferences"><Settings2 className="h-3.5 w-3.5" /></button>
            <button type="button" onClick={startListening} disabled={sending} className={`console-dock-button ${listening ? "is-listening" : ""}`} aria-label={listening ? "Stop microphone" : "Start microphone"} title="Voice input">{listening ? <MicOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}</button>
            <button type="submit" disabled={sending || (!draft.trim() && !selectedImage && !selectedFile)} className="console-dock-send" aria-label="Send message" title="Send">{sending ? <LoaderCircle className="h-3.5 w-3.5 animate-spin" /> : <ArrowUp className="h-3.5 w-3.5" />}</button>
          </form>
          <div className="flex items-center justify-between px-2 pt-1.5 text-[8px] text-slate-700"><span>Enter · send &nbsp; Shift + Enter · new line</span><span className="hidden sm:inline">Browser voice · owner-gated actions</span></div>
          {(notice || voiceStatus) && <div role="status" className="mt-1.5 flex items-center justify-between rounded-lg border border-amber-100/10 bg-[#12131a]/95 px-3 py-2 text-[9px] text-amber-100/80">{notice || voiceStatus}<button type="button" onClick={() => { setNotice(""); setVoiceStatus(""); }} aria-label="Dismiss message"><X className="h-3 w-3" /></button></div>}
        </div>
      </main>
    </div>
  );
}

function MetricTile({ label, value, unit }: { label: string; value?: number; unit: string }) {
  const numeric = typeof value === "number" ? Math.max(0, Math.min(100, value)) : undefined;
  return <div className="rounded-xl border border-white/[0.06] bg-white/[0.025] p-3"><div className="flex items-baseline justify-between"><span className="text-[9px] uppercase tracking-[0.12em] text-slate-500">{label}</span><span className="font-mono text-sm text-slate-200">{numberOrDash(value)}<small className="ml-0.5 text-[9px] text-slate-500">{unit}</small></span></div><div className="mt-2 h-1 overflow-hidden rounded-full bg-white/[0.05]"><div className="h-full rounded-full bg-cyan-100/60 transition-all" style={{ width: `${numeric ?? 0}%` }} /></div></div>;
}

function NodeRow({ node }: { node: ClusterNode }) {
  const online = Boolean(node.is_online);
  return <div className="flex items-center gap-2.5 rounded-xl border border-white/[0.045] bg-white/[0.018] px-3 py-2.5"><span className={`h-1.5 w-1.5 shrink-0 rounded-full ${online ? "bg-emerald-300 shadow-[0_0_9px_rgba(110,231,183,0.55)]" : node.cooldown_remaining_seconds ? "bg-amber-300" : "bg-slate-600"}`} /><div className="min-w-0 flex-1"><div className="flex items-center justify-between gap-2"><span className="truncate text-[10px] font-medium text-slate-200">{node.node_name || node.node_id}</span><span className={`text-[8px] uppercase tracking-[0.12em] ${online ? "text-emerald-200" : "text-slate-600"}`}>{online ? "Online" : node.cooldown_remaining_seconds ? `Retry ${Math.ceil(node.cooldown_remaining_seconds)}s` : "Offline"}</span></div><div className="mt-1 flex items-center justify-between gap-2"><span className="truncate font-mono text-[8px] text-slate-600">{node.primary_model || node.node_id}</span>{(node.recovered_requests || 0) > 0 && <span className="shrink-0 text-[8px] text-cyan-100/70">{node.recovered_requests} recovered</span>}</div></div></div>;
}

function ConnectionRow({ label, value, ok }: { label: string; value: string; ok: boolean }) {
  return <div className="flex items-center justify-between gap-3"><span className="text-slate-500">{label}</span><span className="flex items-center gap-1.5 text-slate-300"><span className={`h-1.5 w-1.5 rounded-full ${ok ? "bg-emerald-300" : "bg-amber-300"}`} />{value}</span></div>;
}

function ChatBubble({ message }: { message: ChatMessage }) {
  return <div className={`flex gap-2.5 ${message.role === "user" ? "justify-end" : "justify-start"}`}>
    {message.role === "assistant" && <div className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-xl border ${message.error ? "border-rose-200/15 bg-rose-200/[0.05] text-rose-200" : "border-cyan-100/15 bg-cyan-100/[0.04] text-cyan-100"}`}>{message.error ? <AlertTriangle className="h-3.5 w-3.5" /> : <Bot className="h-3.5 w-3.5" />}</div>}
    <div className={`max-w-[90%] rounded-2xl border px-3.5 py-3 md:max-w-[82%] 4k:px-5 4k:py-4 ${message.role === "user" ? "border-indigo-200/15 bg-indigo-300/[0.075]" : message.error ? "border-rose-200/10 bg-rose-200/[0.035]" : "border-white/[0.055] bg-white/[0.025]"}`}>
      <div className="mb-1 flex items-center justify-between gap-6 text-[8px] uppercase tracking-[0.15em] text-slate-600"><span>{message.role === "user" ? "You" : "ULTRON"}</span><span>{message.timestamp}</span></div>
      {message.imagePreview && <img src={message.imagePreview} alt="User attached image" className="mb-2 max-h-52 rounded-xl border border-white/10 object-contain" />}
      {message.fileName && <div className="mb-2 flex items-center gap-1.5 text-[9px] text-cyan-100/70"><FileText className="h-3 w-3" />{message.fileName}</div>}
      <p className="whitespace-pre-wrap text-[11px] leading-[1.75] text-slate-200 md:text-[12px] 4k:text-[14px]">{message.text}</p>
      {message.language && <div className="mt-2 font-mono text-[8px] uppercase text-slate-600">{message.language}</div>}
    </div>
    {message.role === "user" && <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-xl border border-white/[0.08] bg-white/[0.035] text-[9px] font-medium text-slate-300">ME</div>}
  </div>;
}
