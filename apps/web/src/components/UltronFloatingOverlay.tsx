"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { Activity, Bot, CheckCircle2, ChevronDown, Mic, MicOff, Send, ShieldAlert, Sparkles, X } from "lucide-react";

type OverlayMessage = { id: string; role: "user" | "assistant"; text: string };
type MissionSnapshot = {
  mission_id?: string;
  title?: string;
  status?: string;
  progress?: number;
  requires_approval?: boolean;
  steps?: Array<{ name?: string; status?: string }>;
};

/** A dashboard-level assistant overlay. It uses the existing owner-authenticated chat API. */
export default function UltronFloatingOverlay() {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [messages, setMessages] = useState<OverlayMessage[]>([]);
  const [sending, setSending] = useState(false);
  const [listening, setListening] = useState(false);
  const [systemState, setSystemState] = useState("Checking");
  const [mission, setMission] = useState<MissionSnapshot | null>(null);
  const [notice, setNotice] = useState("");
  const sessionId = useRef(`ultron_overlay_${Date.now().toString(36)}`);
  const recognitionRef = useRef<any>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const refreshStatus = useCallback(async () => {
    try {
      const response = await fetch("/api/v1/command-centre/status", { credentials: "include" });
      if (!response.ok) throw new Error(`Status check failed (${response.status})`);
      const data = await response.json();
      setSystemState(data.is_emergency_stopped ? "Emergency stopped" : data.operational_mode || "Ready");
    } catch {
      setSystemState("Backend unavailable");
    }
  }, []);

  useEffect(() => {
    if (!open) return;
    void refreshStatus();
    const timer = window.setInterval(() => void refreshStatus(), 15000);
    window.setTimeout(() => inputRef.current?.focus(), 80);
    return () => window.clearInterval(timer);
  }, [open, refreshStatus]);

  const speakReply = (text: string, language?: string) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    const requested = language === "ta" ? "ta-IN" : language === "tanglish" ? "en-IN" : "en-US";
    utterance.lang = requested;
    const voices = window.speechSynthesis.getVoices();
    let chosenUri = "";
    let persona = "jarvis";
    try {
      chosenUri = localStorage.getItem("ultron.voice.voiceURI") || "";
      persona = localStorage.getItem("ultron.voice.persona") || "jarvis";
    } catch { /* speech can still use the browser's default voice */ }
    const voice = voices.find((item) => item.voiceURI === chosenUri && item.lang.toLowerCase().startsWith(requested.slice(0, 2).toLowerCase()))
      || voices.find((item) => item.lang.toLowerCase() === requested.toLowerCase())
      || voices.find((item) => item.lang.toLowerCase().startsWith(requested.slice(0, 2).toLowerCase()));
    if (voice) utterance.voice = voice;
    utterance.pitch = persona === "ultron" ? 0.72 : 0.96;
    utterance.rate = persona === "ultron" ? 0.92 : 1;
    window.speechSynthesis.speak(utterance);
  };

  const sendMessage = async (value: string) => {
    const text = value.trim();
    if (!text || sending) return;
    setDraft("");
    setNotice("");
    setMessages((current) => [...current, { id: `user_${Date.now()}`, role: "user" as const, text }].slice(-12));
    setSending(true);
    try {
      const response = await fetch("/api/v1/command-centre/chat", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, session_id: sessionId.current }),
      });
      if (!response.ok) throw new Error(`Chat request failed (${response.status})`);
      const data = await response.json();
      const reply = typeof data.text === "string" ? data.text : "ULTRON returned an empty response.";
      setMessages((current) => [...current, { id: `assistant_${Date.now()}`, role: "assistant" as const, text: reply }].slice(-12));
      setMission(data.mission_payload || null);
      if (data.is_emergency_stopped) setSystemState("Emergency stopped");
      speakReply(reply, data.language);
    } catch (error) {
      const reason = error instanceof Error ? error.message : "Unknown connection error";
      setNotice(`I couldn't reach ULTRON: ${reason}.`);
    } finally {
      setSending(false);
      void refreshStatus();
    }
  };

  const startVoiceInput = () => {
    const SpeechRecognition = typeof window !== "undefined"
      ? (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
      : null;
    if (!SpeechRecognition) {
      setNotice("Microphone recognition is not available in this browser. You can still type here.");
      return;
    }
    if (listening) {
      recognitionRef.current?.stop();
      setListening(false);
      return;
    }
    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = localStorage.getItem("ultron.voice.language") || "en-US";
    recognition.onresult = (event: any) => {
      const transcript = String(event.results?.[0]?.[0]?.transcript || "").trim();
      setListening(false);
      if (transcript) void sendMessage(transcript);
      else setNotice("I didn't catch that. Try again or type your request.");
    };
    recognition.onerror = (event: any) => {
      setListening(false);
      setNotice(event?.error === "not-allowed" ? "Allow microphone access in your browser, then try again." : `Microphone error: ${event?.error || "unknown error"}`);
    };
    recognition.onend = () => setListening(false);
    recognitionRef.current = recognition;
    setNotice("Listening…");
    setListening(true);
    try { recognition.start(); } catch { setListening(false); setNotice("Microphone could not start. Try again."); }
  };

  const statusLabel = systemState.toLowerCase().includes("emergency") ? "HALTED" : systemState.toLowerCase().includes("unavailable") ? "OFFLINE" : sending ? "WORKING" : listening ? "LISTENING" : "READY";
  const progress = Math.max(0, Math.min(100, Number(mission?.progress) || 0));

  return (
    <div className="fixed bottom-5 right-5 z-[80] flex flex-col items-end gap-3 font-sans" aria-label="ULTRON floating assistant">
      {open && (
        <section className="flex max-h-[min(78vh,720px)] w-[min(410px,calc(100vw-2rem))] flex-col overflow-hidden rounded-2xl border border-cyan-500/30 bg-slate-950/95 text-slate-100 shadow-[0_20px_80px_rgba(0,0,0,0.65)] backdrop-blur-xl" aria-label="ULTRON assistant panel">
          <header className="flex items-center justify-between border-b border-slate-800 bg-slate-900/80 px-4 py-3">
            <div className="flex items-center gap-3">
              <div className="relative flex h-10 w-10 items-center justify-center rounded-full border border-cyan-400/50 bg-cyan-950/70 text-cyan-300 shadow-[0_0_22px_rgba(34,211,238,0.25)]">
                <Activity className="h-5 w-5" />
                <span className={`absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full ${statusLabel === "HALTED" || statusLabel === "OFFLINE" ? "bg-red-500" : listening ? "animate-pulse bg-rose-400" : "bg-emerald-400"}`} />
              </div>
              <div>
                <div className="text-sm font-bold tracking-[0.18em]">ULTRON</div>
                <div className="text-[10px] font-mono uppercase tracking-widest text-slate-400">{statusLabel} · {systemState}</div>
              </div>
            </div>
            <button type="button" onClick={() => setOpen(false)} className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white" aria-label="Minimize ULTRON"><ChevronDown className="h-4 w-4" /></button>
          </header>

          {mission && (
            <div className="border-b border-slate-800 bg-slate-900/45 px-4 py-3">
              <div className="mb-2 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-xs font-semibold"><CheckCircle2 className="h-4 w-4 text-cyan-400" /> Task activity</div>
                <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-mono text-cyan-300">{mission.status || "RECORDED"}</span>
              </div>
              <div className="truncate text-xs text-slate-300">{mission.title || "Latest request"}</div>
              <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-800"><div className="h-full rounded-full bg-gradient-to-r from-cyan-400 to-violet-500 transition-all" style={{ width: `${progress}%` }} /></div>
              <div className="mt-2 space-y-1">
                {(mission.steps || []).slice(0, 3).map((step, index) => <div key={`${step.name || "step"}_${index}`} className="flex items-start gap-2 text-[10px] text-slate-400"><span className="mt-1 h-1 w-1 shrink-0 rounded-full bg-cyan-500" />{step.name || step.status || "Task step"}</div>)}
                {mission.requires_approval && <div className="flex items-center gap-1.5 pt-1 text-[10px] text-amber-300"><ShieldAlert className="h-3.5 w-3.5" /> Waiting for owner approval</div>}
              </div>
              {mission.mission_id && <div className="mt-2 truncate font-mono text-[9px] text-slate-600">Task {mission.mission_id}</div>}
            </div>
          )}

          <div className="flex min-h-40 flex-1 flex-col gap-3 overflow-y-auto px-4 py-3" aria-live="polite">
            {messages.length === 0 && <div className="my-auto rounded-xl border border-slate-800 bg-slate-900/50 p-4 text-center"><Sparkles className="mx-auto mb-2 h-5 w-5 text-cyan-400" /><p className="text-sm font-medium">Ready when you are.</p><p className="mt-1 text-xs text-slate-400">Ask a question or give ULTRON a task. Approval rules still apply.</p></div>}
            {messages.map((message) => <div key={message.id} className={`max-w-[90%] whitespace-pre-wrap rounded-xl px-3 py-2 text-xs leading-relaxed ${message.role === "user" ? "ml-auto bg-indigo-600/80 text-white" : "mr-auto border border-slate-800 bg-slate-900 text-slate-200"}`}><span className="mb-1 block text-[9px] font-bold uppercase tracking-widest opacity-60">{message.role === "user" ? "You" : "ULTRON"}</span>{message.text}</div>)}
            {sending && <div className="mr-auto flex items-center gap-2 rounded-xl border border-slate-800 bg-slate-900 px-3 py-2 text-xs text-slate-400"><Bot className="h-4 w-4 animate-pulse text-cyan-400" /> ULTRON is processing…</div>}
          </div>

          {notice && <div role="status" className="border-t border-slate-800 px-4 py-2 text-[11px] text-amber-200">{notice}</div>}
          <form onSubmit={(event) => { event.preventDefault(); void sendMessage(draft); }} className="flex items-end gap-2 border-t border-slate-800 bg-slate-900/70 p-3">
            <button type="button" onClick={startVoiceInput} disabled={sending} className={`rounded-xl border p-2.5 transition-colors ${listening ? "animate-pulse border-rose-500/60 bg-rose-950 text-rose-300" : "border-slate-700 bg-slate-950 text-slate-300 hover:text-cyan-300"}`} aria-label={listening ? "Stop microphone" : "Speak to ULTRON"} title="Voice request">
              {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            </button>
            <textarea ref={inputRef} value={draft} onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void sendMessage(draft); } }} rows={1} placeholder="Talk or type a request…" className="max-h-24 min-h-10 flex-1 resize-y rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-xs text-white outline-none placeholder:text-slate-500 focus:border-cyan-500" />
            <button type="submit" disabled={sending || !draft.trim()} className="rounded-xl bg-cyan-600 p-2.5 text-white transition hover:bg-cyan-500 disabled:cursor-not-allowed disabled:opacity-40" aria-label="Send to ULTRON"><Send className="h-4 w-4" /></button>
          </form>
          <div className="px-4 pb-2 text-[9px] text-slate-600">In-dashboard voice overlay · browser mic and system voice</div>
        </section>
      )}

      <button type="button" onClick={() => setOpen((value) => !value)} className="group relative flex h-16 w-16 items-center justify-center rounded-full border border-cyan-300/60 bg-slate-950/95 text-cyan-300 shadow-[0_0_35px_rgba(34,211,238,0.28)] transition hover:scale-105 hover:shadow-[0_0_45px_rgba(34,211,238,0.42)]" aria-label={open ? "Close ULTRON overlay" : "Open ULTRON assistant overlay"}>
        <span className="absolute inset-1 rounded-full border border-cyan-500/40 transition group-hover:animate-ping" />
        {open ? <X className="h-6 w-6" /> : <Activity className="h-6 w-6" />}
        <span className="absolute -left-2 -top-1 rounded-full border border-slate-700 bg-slate-900 px-1.5 py-0.5 text-[8px] font-mono tracking-wider text-cyan-300">{statusLabel}</span>
      </button>
    </div>
  );
}
