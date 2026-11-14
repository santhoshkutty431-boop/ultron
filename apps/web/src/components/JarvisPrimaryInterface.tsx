"use client";

import React, { useState, useEffect, useRef, useCallback } from "react";
import {
  Send,
  Mic,
  MicOff,
  Volume2,
  VolumeX,
  Paperclip,
  Image as ImageIcon,
  Zap,
  Shield,
  AlertOctagon,
  Settings,
  Sparkles,
  Bot,
  User,
  CheckCircle,
  XCircle,
  Clock,
  Layers,
  ChevronRight,
  Square,
  RefreshCw,
  Terminal,
  ExternalLink,
} from "lucide-react";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  language?: string;
  timestamp: string;
  imagePreview?: string;
  fileName?: string;
  missionPayload?: any;
}

interface JarvisPrimaryInterfaceProps {
  onOpenAdvanced: () => void;
}

export default function JarvisPrimaryInterface({ onOpenAdvanced }: JarvisPrimaryInterfaceProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "initial_greeting",
      role: "assistant",
      text: "Hello. I’m ready to help, and I’ll distinguish a recorded plan from an action that actually ran.",
      language: "en",
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    },
  ]);

  const [input, setInput] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [systemReady, setSystemReady] = useState(false);
  const [isEmergencyStopped, setIsEmergencyStopped] = useState(false);
  const [activeMission, setActiveMission] = useState<any>(null);

  // Audio & Voice state
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [isListening, setIsListening] = useState(false);

  // Attachments state
  const [selectedImage, setSelectedImage] = useState<string | null>(null);
  const [selectedFile, setSelectedFile] = useState<{ name: string; base64: string } | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const recognitionRef = useRef<any>(null);

  // Auto-scroll to bottom of chat
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isSending, activeMission]);

  // Voice speech synthesis helper
  const speakText = useCallback(
    (text: string, lang: string = "en") => {
      if (!voiceEnabled || typeof window === "undefined" || !("speechSynthesis" in window)) return;
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      if (lang === "ta") {
        utterance.lang = "ta-IN";
      } else {
        utterance.lang = "en-US";
      }
      utterance.rate = 1.05;
      utterance.pitch = 1.0;
      window.speechSynthesis.speak(utterance);
    },
    [voiceEnabled]
  );

  // Web Speech Recognition setup
  useEffect(() => {
    if (typeof window !== "undefined") {
      const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
      if (SpeechRecognition) {
        const recognition = new SpeechRecognition();
        recognition.continuous = false;
        recognition.interimResults = false;
        recognition.lang = "en-US";

        recognition.onresult = (event: any) => {
          const transcript = event.results[0][0].transcript;
          setInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
          setIsListening(false);
        };

        recognition.onerror = () => {
          setIsListening(false);
        };

        recognition.onend = () => {
          setIsListening(false);
        };

        recognitionRef.current = recognition;
      }
    }
  }, []);

  const toggleListening = () => {
    if (!recognitionRef.current) {
      alert("Speech recognition is not supported in this browser.");
      return;
    }
    if (isListening) {
      recognitionRef.current.stop();
      setIsListening(false);
    } else {
      try {
        recognitionRef.current.start();
        setIsListening(true);
      } catch (err) {
        setIsListening(false);
      }
    }
  };

  // Check system status on mount
  useEffect(() => {
    const checkStatus = async () => {
      try {
        const res = await fetch("/api/v1/command-centre/status");
        if (res.ok) {
          const data = await res.json();
          setIsEmergencyStopped(data.is_emergency_stopped || false);
          setSystemReady(!data.is_emergency_stopped);
        }
      } catch {
        // Fallback
      }
    };
    checkStatus();
    const interval = setInterval(checkStatus, 15000);
    return () => clearInterval(interval);
  }, []);

  // Image upload handler
  const handleImageSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = (event) => {
        setSelectedImage(event.target?.result as string);
      };
      reader.readAsDataURL(file);
    }
  };

  // File upload handler
  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = (event) => {
        setSelectedFile({
          name: file.name,
          base64: event.target?.result as string,
        });
      };
      reader.readAsDataURL(file);
    }
  };

  // Main message sender
  const handleSendMessage = async (customText?: string) => {
    const textToSend = customText || input;
    if (!textToSend.trim() && !selectedImage && !selectedFile) return;

    const userMsg: ChatMessage = {
      id: `usr_${Date.now()}`,
      role: "user",
      text: textToSend,
      imagePreview: selectedImage || undefined,
      fileName: selectedFile?.name || undefined,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };

    setMessages((prev) => [...prev, userMsg]);
    if (!customText) setInput("");
    const imgData = selectedImage;
    const fileData = selectedFile;
    setSelectedImage(null);
    setSelectedFile(null);
    setIsSending(true);

    try {
      const res = await fetch("/api/v1/command-centre/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: textToSend || "Analyze attached file",
          image_base64: imgData || undefined,
          file_name: fileData?.name || undefined,
          file_content_base64: fileData?.base64 || undefined,
        }),
      });

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const data = await res.json();
      const assistantMsg: ChatMessage = {
        id: `asst_${Date.now()}`,
        role: "assistant",
        text: data.text,
        language: data.language,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        missionPayload: data.mission_payload || undefined,
      };

      if (data.mission_created && data.mission_payload) {
        setActiveMission(data.mission_payload);
      }

      setMessages((prev) => [...prev, assistantMsg]);
      speakText(data.text, data.language);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err_${Date.now()}`,
          role: "assistant",
          text: "I encountered an error connecting to ULTRON Core. Please ensure the backend is running.",
          language: "en",
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
    } finally {
      setIsSending(false);
    }
  };

  // Stop running mission
  const handleStopMission = async () => {
    if (!activeMission) return;
    try {
      await fetch("/api/v1/command-centre/stop-mission", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mission_id: activeMission.mission_id }),
      });
      setActiveMission((prev: any) => ({ ...prev, status: "STOPPED" }));
      setMessages((prev) => [
        ...prev,
        {
          id: `stop_${Date.now()}`,
          role: "assistant",
          text: "Active mission halted gracefully. Parallel workers returned to pool.",
          language: "en",
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
    } catch (e) {
      console.error("Stop mission error:", e);
    }
  };

  // Emergency stop trigger
  const handleEmergencyStop = async () => {
    if (!confirm("CONFIRM EMERGENCY STOP: This will immediately trip the circuit breaker and freeze all operations!")) return;
    try {
      await fetch("/api/v1/command-centre/emergency-stop", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reason: "One-click emergency halt from JARVIS primary interface" }),
      });
      setIsEmergencyStopped(true);
      setSystemReady(false);
      setMessages((prev) => [
        ...prev,
        {
          id: `es_${Date.now()}`,
          role: "assistant",
          text: "EMERGENCY STOP TRIPPED. All capability execution locked. Use Advanced Cockpit to authorize resumption.",
          language: "en",
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
    } catch (e) {
      console.error(e);
    }
  };

  return (
    <div className="flex flex-col h-screen w-full bg-[#07090e] text-slate-100 font-sans select-none overflow-hidden">
      {/* ─── 1. Futuristic Header HUD ────────────────────────────────────────── */}
      <header className="h-16 px-6 border-b border-slate-800/80 bg-slate-950/80 backdrop-blur-md flex items-center justify-between z-30 shrink-0">
        {/* ULTRON Core Identity */}
        <div className="flex items-center gap-3">
          <div className="relative flex items-center justify-center w-9 h-9 rounded-xl bg-gradient-to-br from-cyan-500 via-indigo-600 to-purple-600 p-[1px] shadow-lg shadow-indigo-500/20">
            <div className="w-full h-full bg-slate-950 rounded-xl flex items-center justify-center">
              <Zap className="w-4 h-4 text-cyan-400 fill-cyan-400/20" />
            </div>
            <span className="absolute -top-0.5 -right-0.5 flex h-2.5 w-2.5">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-cyan-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-cyan-500"></span>
            </span>
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-sm font-black tracking-wider text-white">ULTRON</span>
              <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-indigo-950/80 text-indigo-400 border border-indigo-800/60 font-bold uppercase">
                v1.0
              </span>
            </div>
            <p className="text-[10px] text-slate-400 tracking-tight font-mono">ULTRON Assistant</p>
          </div>
        </div>

        {/* Center System Status HUD */}
        <div className="hidden md:flex items-center gap-3 text-xs font-mono">
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-slate-900/90 border border-slate-800 text-slate-300">
            <span className={`w-2 h-2 rounded-full ${systemReady ? "bg-emerald-400 animate-pulse" : "bg-red-500"}`} />
            <span className="text-[11px] font-semibold">
              {isEmergencyStopped ? "EMERGENCY STOPPED" : systemReady ? "SYSTEM READY" : "STATUS UNAVAILABLE"}
            </span>
          </div>
        </div>

        {/* Right Action Tools */}
        <div className="flex items-center gap-2.5">
          {/* Voice Toggle */}
          <button
            onClick={() => setVoiceEnabled(!voiceEnabled)}
            className={`p-2 rounded-lg border text-xs font-medium transition-all flex items-center gap-1.5 ${
              voiceEnabled
                ? "bg-slate-900 border-slate-800 text-cyan-400 hover:bg-slate-800"
                : "bg-slate-950 border-slate-900 text-slate-500 hover:text-slate-300"
            }`}
            title={voiceEnabled ? "Voice Output Enabled" : "Voice Output Muted"}
          >
            {voiceEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
            <span className="hidden sm:inline text-[11px]">{voiceEnabled ? "Voice" : "Muted"}</span>
          </button>

          {/* Emergency Stop Button */}
          {!isEmergencyStopped ? (
            <button
              onClick={handleEmergencyStop}
              className="bg-red-950/80 hover:bg-red-900 text-red-400 hover:text-white border border-red-800/60 px-3 py-1.5 rounded-lg text-xs font-bold uppercase tracking-wider flex items-center gap-1.5 transition-all shadow-sm"
              title="Trip System Emergency Stop"
            >
              <AlertOctagon className="w-3.5 h-3.5 text-red-400" />
              <span className="hidden sm:inline">Halt</span>
            </button>
          ) : (
            <span className="bg-red-600 text-white px-2.5 py-1 rounded text-xs font-extrabold uppercase animate-pulse">
              STOPPED
            </span>
          )}

          {/* Advanced Cockpit Button */}
          <button
            onClick={onOpenAdvanced}
            className="bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white font-bold px-3.5 py-1.5 rounded-lg text-xs flex items-center gap-1.5 shadow-lg shadow-indigo-600/25 transition-all cursor-pointer"
          >
            <Settings className="w-3.5 h-3.5" />
            <span>Advanced Cockpit</span>
          </button>
        </div>
      </header>

      {/* ─── 2. Conversational Stream Workspace ──────────────────────────────── */}
      <main className="flex-1 overflow-y-auto px-4 md:px-8 py-6 space-y-6 flex flex-col justify-between">
        <div className="max-w-4xl w-full mx-auto space-y-6">
          {/* Welcome Hero Banner (Shows on initial load) */}
          {messages.length === 1 && (
            <div className="py-8 text-center space-y-4">
              <div className="w-16 h-16 mx-auto rounded-2xl bg-gradient-to-tr from-cyan-500 via-indigo-600 to-purple-600 p-[1px] shadow-2xl shadow-indigo-500/25 flex items-center justify-center">
                <div className="w-full h-full bg-slate-950 rounded-2xl flex items-center justify-center">
                  <Sparkles className="w-8 h-8 text-cyan-400" />
                </div>
              </div>
              <div>
                <h2 className="text-xl md:text-2xl font-black tracking-tight text-white">
                  ULTRON SUPER AGENT
                </h2>
                <p className="text-xs text-slate-400 mt-1">
                  Powered by ULTRON Core • Mission Orchestration
                </p>
              </div>

              {/* Quick Action Suggestion Chips */}
              <div className="pt-2 flex flex-wrap gap-2 justify-center max-w-2xl mx-auto">
                {[
                  { label: "🚀 Build Android Shopping App", query: "Build an Android shopping marketplace application" },
                  { label: "💬 Enakku Android app venum (Tanglish)", query: "Enakku oru Android shopping application create pannanum" },
                  { label: "🌐 Research Latest AI Models", query: "Research the latest AI models and prepare a comparison" },
                  { label: "📱 Check Connected Devices", query: "Check my connected Android device" },
                  { label: "🎨 Plan an image-generation task", query: "Plan an image-generation workflow for a futuristic cyberpunk AI interface" },
                ].map((chip) => (
                  <button
                    key={chip.label}
                    onClick={() => handleSendMessage(chip.query)}
                    className="bg-slate-900/90 hover:bg-slate-800 text-slate-300 hover:text-white border border-slate-800 hover:border-slate-700 text-xs px-3.5 py-1.5 rounded-full transition-all cursor-pointer font-medium"
                  >
                    {chip.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Chat Messages */}
          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex gap-3.5 ${msg.role === "user" ? "justify-end" : "justify-start"}`}
            >
              {msg.role === "assistant" && (
                <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-indigo-600 to-cyan-600 p-[1px] shrink-0 self-start shadow-md shadow-indigo-600/20">
                  <div className="w-full h-full bg-slate-950 rounded-xl flex items-center justify-center">
                    <Bot className="w-4 h-4 text-cyan-400" />
                  </div>
                </div>
              )}

              <div
                className={`max-w-[85%] md:max-w-[75%] rounded-2xl px-5 py-4 text-xs md:text-sm leading-relaxed space-y-3 shadow-xl ${
                  msg.role === "user"
                    ? "bg-gradient-to-br from-indigo-600 to-indigo-700 text-white rounded-tr-none"
                    : "bg-slate-900/90 border border-slate-800/90 text-slate-200 rounded-tl-none backdrop-blur-sm"
                }`}
              >
                {/* Image Attachment Preview */}
                {msg.imagePreview && (
                  <div className="rounded-xl overflow-hidden border border-white/10 max-w-sm mb-2">
                    <img src={msg.imagePreview} alt="User attachment" className="w-full h-auto object-cover max-h-64" />
                  </div>
                )}

                {/* File Attachment Indicator */}
                {msg.fileName && (
                  <div className="flex items-center gap-2 p-2 rounded-lg bg-black/20 text-xs font-mono mb-2">
                    <Paperclip className="w-3.5 h-3.5 text-cyan-400" />
                    <span>{msg.fileName}</span>
                  </div>
                )}

                {/* Text Content */}
                <p className="whitespace-pre-wrap">{msg.text}</p>

                {/* Autonomous Mission Progress Card */}
                {msg.missionPayload && (
                  <div className="bg-slate-950/90 border border-indigo-900/60 rounded-xl p-4 space-y-3 mt-3 text-xs">
                    <div className="flex items-center justify-between border-b border-slate-800/80 pb-2.5">
                      <div className="flex items-center gap-2">
                        <Zap className="w-4 h-4 text-cyan-400" />
                        <span className="font-bold text-white text-xs md:text-sm">{msg.missionPayload.title}</span>
                      </div>
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider font-mono ${
                        msg.missionPayload.status === "COMPLETED"
                          ? "bg-emerald-950 text-emerald-400 border border-emerald-800"
                          : "bg-indigo-950 text-indigo-400 border border-indigo-800 animate-pulse"
                      }`}>
                        {msg.missionPayload.status}
                      </span>
                    </div>

                    {/* Progress Bar */}
                    <div className="space-y-1">
                      <div className="flex justify-between text-[11px] text-slate-400 font-mono">
                        <span>Task Progress</span>
                        <span className="text-cyan-400 font-bold">{msg.missionPayload.progress ?? 65}%</span>
                      </div>
                      <div className="w-full bg-slate-900 rounded-full h-2 overflow-hidden border border-slate-800">
                        <div
                          className="bg-gradient-to-r from-cyan-500 via-indigo-500 to-purple-500 h-2 rounded-full transition-all duration-500"
                          style={{ width: `${msg.missionPayload.progress ?? 65}%` }}
                        />
                      </div>
                    </div>

                    {/* Assigned Departments & Skills */}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-[11px] pt-1">
                      {msg.missionPayload.assigned_departments && (
                        <div className="bg-slate-900/70 p-2 rounded-lg border border-slate-800/60">
                          <span className="text-slate-400 block text-[10px] uppercase font-bold">Departments</span>
                          <span className="text-white font-medium">{msg.missionPayload.assigned_departments.join(", ")}</span>
                        </div>
                      )}
                      {msg.missionPayload.required_skills && (
                        <div className="bg-slate-900/70 p-2 rounded-lg border border-slate-800/60">
                          <span className="text-slate-400 block text-[10px] uppercase font-bold">Active Skills</span>
                          <span className="text-indigo-400 font-mono">{msg.missionPayload.required_skills.join(", ")}</span>
                        </div>
                      )}
                    </div>

                    {/* Steps Checklist */}
                    {msg.missionPayload.steps && (
                      <div className="space-y-1.5 pt-1">
                        <span className="text-[10px] text-slate-400 uppercase font-bold block">Execution Timeline</span>
                        {msg.missionPayload.steps.map((st: any, idx: number) => (
                          <div key={idx} className="flex items-center gap-2 text-[11px] text-slate-300">
                            {st.status === "COMPLETED" ? (
                              <CheckCircle className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                            ) : st.status === "IN_PROGRESS" ? (
                              <Clock className="w-3.5 h-3.5 text-cyan-400 shrink-0 animate-spin" />
                            ) : (
                              <div className="w-3.5 h-3.5 rounded-full border border-slate-700 shrink-0" />
                            )}
                            <span className={st.status === "COMPLETED" ? "line-through text-slate-500" : ""}>{st.name}</span>
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Stop Mission Control Button */}
                    {msg.missionPayload.can_stop === true && msg.missionPayload.status !== "COMPLETED" && (
                      <div className="pt-2 flex justify-end">
                        <button
                          onClick={handleStopMission}
                          className="px-3 py-1 bg-red-950/80 hover:bg-red-900 text-red-300 border border-red-800/60 rounded-md text-[11px] font-bold flex items-center gap-1.5 transition-all"
                        >
                          <Square className="w-3 h-3 fill-current" />
                          <span>Stop Mission</span>
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {/* Footer Timestamp & Language */}
                <div className="flex items-center justify-between text-[10px] text-slate-400 font-mono pt-1">
                  <span>{msg.timestamp}</span>
                  {msg.language && (
                    <span className="uppercase font-bold text-slate-500">
                      [{msg.language}]
                    </span>
                  )}
                </div>
              </div>

              {msg.role === "user" && (
                <div className="w-8 h-8 rounded-xl bg-slate-800 p-[1px] shrink-0 self-start">
                  <div className="w-full h-full bg-slate-900 rounded-xl flex items-center justify-center">
                    <User className="w-4 h-4 text-slate-300" />
                  </div>
                </div>
              )}
            </div>
          ))}

          {/* Typing / Generating Indicator */}
          {isSending && (
            <div className="flex gap-3 items-center text-xs text-slate-400 font-mono">
              <div className="w-8 h-8 rounded-xl bg-slate-900 border border-slate-800 flex items-center justify-center">
                <Bot className="w-4 h-4 text-cyan-400 animate-pulse" />
              </div>
              <div className="flex items-center gap-1.5 bg-slate-900 px-4 py-2 rounded-xl border border-slate-800">
                <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 animate-bounce" />
                <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 animate-bounce delay-150" />
                <span className="w-1.5 h-1.5 rounded-full bg-purple-400 animate-bounce delay-300" />
                <span className="ml-2 text-[11px] text-slate-400">ULTRON is assessing the request…</span>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>
      </main>

      {/* ─── 3. Modern Interactive Input Dock ───────────────────────────────── */}
      <footer className="p-4 md:p-6 bg-slate-950/90 border-t border-slate-800/80 backdrop-blur-md z-30 shrink-0">
        <div className="max-w-4xl w-full mx-auto space-y-3">
          {/* Staged Image / File Previews */}
          {(selectedImage || selectedFile) && (
            <div className="flex items-center gap-3 p-2 bg-slate-900/90 rounded-xl border border-slate-800 w-fit">
              {selectedImage && (
                <div className="relative">
                  <img src={selectedImage} alt="Staged" className="w-14 h-14 object-cover rounded-lg border border-slate-700" />
                  <button
                    onClick={() => setSelectedImage(null)}
                    className="absolute -top-1.5 -right-1.5 bg-red-600 text-white rounded-full w-4 h-4 flex items-center justify-center text-[10px]"
                  >
                    ×
                  </button>
                </div>
              )}
              {selectedFile && (
                <div className="flex items-center gap-2 px-3 py-2 bg-slate-950 rounded-lg text-xs font-mono">
                  <Paperclip className="w-3.5 h-3.5 text-cyan-400" />
                  <span className="text-white truncate max-w-xs">{selectedFile.name}</span>
                  <button onClick={() => setSelectedFile(null)} className="text-red-400 hover:text-red-300 ml-1">
                    ×
                  </button>
                </div>
              )}
            </div>
          )}

          {/* Interactive Input Form */}
          <div className="relative flex items-center bg-slate-900/90 border border-slate-800 focus-within:border-cyan-500/80 rounded-2xl shadow-xl transition-all">
            {/* Attachment Actions */}
            <div className="flex items-center pl-3 gap-1">
              {/* Image Attachment Button */}
              <button
                type="button"
                onClick={() => imageInputRef.current?.click()}
                className="p-2 text-slate-400 hover:text-cyan-400 rounded-lg hover:bg-slate-800/50 transition-colors"
                title="Attach Screenshot or Image (Moondream Vision)"
              >
                <ImageIcon className="w-4 h-4" />
              </button>
              <input
                type="file"
                ref={imageInputRef}
                onChange={handleImageSelect}
                accept="image/*"
                className="hidden"
              />

              {/* File Attachment Button */}
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="p-2 text-slate-400 hover:text-indigo-400 rounded-lg hover:bg-slate-800/50 transition-colors"
                title="Attach Document or Code"
              >
                <Paperclip className="w-4 h-4" />
              </button>
              <input
                type="file"
                ref={fileInputRef}
                onChange={handleFileSelect}
                className="hidden"
              />

              {/* Voice Microphone Toggle */}
              <button
                type="button"
                onClick={toggleListening}
                className={`p-2 rounded-lg transition-all ${
                  isListening
                    ? "text-red-400 bg-red-950/60 border border-red-800/60 animate-pulse"
                    : "text-slate-400 hover:text-purple-400 hover:bg-slate-800/50"
                }`}
                title={isListening ? "Listening... Click to stop" : "Speak to ULTRON (Microphone)"}
              >
                {isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
              </button>
            </div>

            {/* Main Textarea */}
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleSendMessage();
                }
              }}
              rows={1}
              placeholder="Ask ULTRON anything (English, Tamil, Tanglish)..."
              className="w-full bg-transparent px-3 py-3.5 text-xs md:text-sm text-slate-100 placeholder-slate-500 focus:outline-none resize-none max-h-32"
            />

            {/* Send Button */}
            <div className="pr-3">
              <button
                type="button"
                onClick={() => handleSendMessage()}
                disabled={isSending || (!input.trim() && !selectedImage && !selectedFile)}
                className="w-9 h-9 rounded-xl bg-gradient-to-r from-cyan-500 to-indigo-600 hover:from-cyan-400 hover:to-indigo-500 disabled:opacity-30 disabled:cursor-not-allowed flex items-center justify-center text-white shadow-lg shadow-cyan-500/20 transition-all cursor-pointer"
              >
                <Send className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
