"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Award,
  CheckCircle2,
  Clock,
  Coins,
  Download,
  FileCheck2,
  Film,
  Globe,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  Sliders,
  Sparkles,
  Users,
  XCircle,
} from "lucide-react";

export interface MissionSceneItem {
  id: string;
  scene_number: number;
  title: string;
  visual_description: string;
  generation_prompt: string;
  generation_method: string;
  selected_model: string | null;
  status: string;
  duration_seconds: number;
  credit_cost: number;
  attempt_count: number;
  max_attempts: number;
  downloaded_path: string | null;
  imported_source_media_id: string | null;
  imported_sha256: string | null;
  qa_report: Record<string, any> | null;
  error_code: string | null;
  error_message: string | null;
}

export interface MissionSnapshot {
  mission_id: string;
  project_id: string;
  user_instruction: string;
  status: string;
  current_step: string;
  progress_percent: number;
  pause_reason: string | null;
  error_message: string | null;
  content_category: string;
  target_duration_seconds: number;
  aspect_ratio: string;
  language: string;
  creative_brief: Record<string, any>;
  characters: Array<{
    character_id: string;
    name: string;
    archetype: string;
    appearance: string;
    clothing: string;
    visual_seed: number;
  }>;
  audio_plan: Record<string, any>;
  editing_plan: Record<string, any>;
  browser_session: {
    browser_conversation_id: string | null;
    browser_status: string;
    flow_project_url: string | null;
    flow_account_status: string;
  };
  credits: {
    credit_allowance: number | null;
    credits_estimated: number;
    credits_used: number;
    max_credits_authorized: number;
  };
  revision_count: number;
  max_revisions: number;
  scenes: MissionSceneItem[];
  final_output: {
    render_version_id: string | null;
    mp4_path: string | null;
    sha256_hash: string | null;
    duration_seconds: number | null;
    qa_report: Record<string, any> | null;
    creative_review: Record<string, any> | null;
    approval_request_id: string | null;
    approval_status: string | null;
    final_export_path: string | null;
  };
  audit_events: Array<{
    id: string;
    event_type: string;
    from_status: string | null;
    to_status: string | null;
    actor: string;
    created_at: string | null;
  }>;
}

interface AutopilotMissionPanelProps {
  projectId: string;
}

const HEADERS = {
  "Content-Type": "application/json",
  "X-Session-Token": "dev_session_token_bypass",
};

const TERMINAL_STATUSES = new Set(["COMPLETED", "CANCELLED", "FAILED"]);

export default function AutopilotMissionPanel({ projectId }: AutopilotMissionPanelProps) {
  const [instruction, setInstruction] = useState(
    "Create a two-minute cinematic Tamil animated mystery story with three consistent characters, generate the scenes using my existing Google Flow account, add dialogue, music and sound effects, edit everything, verify the final video and save the finished project."
  );
  const [language, setLanguage] = useState("ta-en");
  const [aspectRatio, setAspectRatio] = useState("9:16");
  const [durationSeconds, setDurationSeconds] = useState(120);
  const [stylePreset, setStylePreset] = useState("CINEMATIC_ANIMATED");
  const [preferredModel, setPreferredModel] = useState("Veo 3.1");
  const [maxCredits, setMaxCredits] = useState(100);

  const [missions, setMissions] = useState<MissionSnapshot[]>([]);
  const [activeMission, setActiveMission] = useState<MissionSnapshot | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const fetchMissions = useCallback(async () => {
    if (!projectId) return;
    try {
      const res = await fetch(`/api/v1/missions?project_id=${encodeURIComponent(projectId)}&limit=15`, {
        headers: HEADERS,
      });
      if (res.ok) {
        const list: MissionSnapshot[] = await res.json();
        setMissions(list);
        setActiveMission((prev) => {
          if (!list.length) return null;
          if (prev) {
            const match = list.find((m) => m.mission_id === prev.mission_id);
            if (match) return match;
          }
          return list[0];
        });
      }
    } catch (e) {
      console.warn("Unable to load missions", e);
    }
  }, [projectId]);

  const refreshActiveMission = useCallback(async (missionId: string) => {
    try {
      const res = await fetch(`/api/v1/missions/${encodeURIComponent(missionId)}`, {
        headers: HEADERS,
      });
      if (res.ok) {
        const snap: MissionSnapshot = await res.json();
        setActiveMission(snap);
        setMissions((prev) => prev.map((m) => (m.mission_id === snap.mission_id ? snap : m)));
      }
    } catch (e) {
      console.warn("Mission poll error", e);
    }
  }, []);

  useEffect(() => {
    fetchMissions();
  }, [fetchMissions]);

  useEffect(() => {
    if (!activeMission || TERMINAL_STATUSES.has(activeMission.status)) return;
    const timer = setInterval(() => {
      refreshActiveMission(activeMission.mission_id);
    }, 4000);
    return () => clearInterval(timer);
  }, [activeMission, refreshActiveMission]);

  const runPost = async (label: string, url: string, body?: Record<string, any>) => {
    setBusyAction(label);
    setActionError(null);
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: HEADERS,
        body: body ? JSON.stringify(body) : "{}",
      });
      const payload = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(payload.detail || `${label} failed (${res.status})`);
      }
      if (payload.mission_id && payload.scenes) {
        setActiveMission(payload);
      } else if (activeMission) {
        await refreshActiveMission(activeMission.mission_id);
      }
      await fetchMissions();
    } catch (e: any) {
      setActionError(e.message || `${label} failed`);
    } finally {
      setBusyAction(null);
    }
  };

  const handleStartMission = () => {
    if (!projectId || !instruction.trim()) return;
    runPost("Starting Mission", "/api/v1/missions/plan", {
      project_id: projectId,
      user_instruction: instruction,
      language,
      aspect_ratio: aspectRatio,
      target_duration_seconds: durationSeconds,
      style_preset: stylePreset,
      preferred_model: preferredModel,
      max_credits_authorized: maxCredits,
      start_temporal_workflow: false,
    });
  };

  const importedCount = activeMission
    ? activeMission.scenes.filter((s) => s.status === "IMPORTED" || s.status === "QA_PASSED").length
    : 0;
  const allScenesImported = Boolean(activeMission && activeMission.scenes.length > 0 && importedCount === activeMission.scenes.length);

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left: Prompt Composer & Persisted Mission Selector */}
        <div className="lg:col-span-1 space-y-4">
          <div className="bg-surface-850 p-5 rounded-xl border border-surface-800 space-y-4">
            <div className="flex items-center justify-between">
              <h4 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-brand-400" />
                One-Instruction Autopilot
              </h4>
              <span className="text-[10px] px-2 py-0.5 rounded bg-brand-500/20 text-brand-300 font-semibold">
                Creator Brain + Flow
              </span>
            </div>

            <textarea
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
              rows={5}
              placeholder="Describe the complete story, language, characters, scenes, mood, and output goals..."
              className="w-full bg-surface-900 border border-surface-700 rounded-lg p-3 text-xs text-white focus:border-brand-500 outline-none resize-y"
            />

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <label className="text-[11px] text-surface-400 block mb-1">Language</label>
                <select
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                  className="w-full bg-surface-900 border border-surface-700 rounded-lg px-2.5 py-2 text-white"
                >
                  <option value="ta-en">Tamil + English</option>
                  <option value="ta">Pure Tamil</option>
                  <option value="en">English</option>
                </select>
              </div>
              <div>
                <label className="text-[11px] text-surface-400 block mb-1">Aspect Ratio</label>
                <select
                  value={aspectRatio}
                  onChange={(e) => setAspectRatio(e.target.value)}
                  className="w-full bg-surface-900 border border-surface-700 rounded-lg px-2.5 py-2 text-white"
                >
                  <option value="9:16">9:16 Vertical</option>
                  <option value="16:9">16:9 Widescreen</option>
                  <option value="1:1">1:1 Square</option>
                  <option value="4:5">4:5 Social</option>
                </select>
              </div>
              <div>
                <label className="text-[11px] text-surface-400 block mb-1">Target Duration (s)</label>
                <input
                  type="number"
                  min={15}
                  max={300}
                  value={durationSeconds}
                  onChange={(e) => setDurationSeconds(Number(e.target.value) || 60)}
                  className="w-full bg-surface-900 border border-surface-700 rounded-lg px-2.5 py-2 text-white"
                />
              </div>
              <div>
                <label className="text-[11px] text-surface-400 block mb-1">Max Flow Credits</label>
                <input
                  type="number"
                  min={0}
                  max={2000}
                  value={maxCredits}
                  onChange={(e) => setMaxCredits(Number(e.target.value) || 100)}
                  className="w-full bg-surface-900 border border-surface-700 rounded-lg px-2.5 py-2 text-white"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <label className="text-[11px] text-surface-400 block mb-1">Visual Style</label>
                <select
                  value={stylePreset}
                  onChange={(e) => setStylePreset(e.target.value)}
                  className="w-full bg-surface-900 border border-surface-700 rounded-lg px-2.5 py-2 text-white"
                >
                  <option value="CINEMATIC_ANIMATED">Cinematic Animated</option>
                  <option value="2D_CARTOON">2D Vibrant Cartoon</option>
                  <option value="3D_PIXAR_INSPIRED">3D Stylized Animation</option>
                  <option value="NOIR_MYSTERY">Atmospheric Mystery</option>
                </select>
              </div>
              <div>
                <label className="text-[11px] text-surface-400 block mb-1">Preferred Flow Model</label>
                <select
                  value={preferredModel}
                  onChange={(e) => setPreferredModel(e.target.value)}
                  className="w-full bg-surface-900 border border-surface-700 rounded-lg px-2.5 py-2 text-white"
                >
                  <option value="Veo 3.1">Veo 3.1</option>
                  <option value="Gemini Omni">Gemini Omni</option>
                  <option value="Nano Banana">Nano Banana</option>
                </select>
              </div>
            </div>

            <button
              onClick={handleStartMission}
              disabled={!projectId || busyAction !== null}
              className="w-full py-2.5 rounded-lg bg-brand-500 hover:bg-brand-600 disabled:opacity-50 text-white text-xs font-bold flex items-center justify-center gap-2 transition-colors"
            >
              <Play className="w-3.5 h-3.5" />
              {busyAction === "Starting Mission" ? "Planning Mission..." : "Start Autonomous Mission"}
            </button>

            {actionError && (
              <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-300 text-xs flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{actionError}</span>
              </div>
            )}
          </div>

          {/* Persisted Mission History */}
          <div className="bg-surface-850 p-4 rounded-xl border border-surface-800 space-y-2.5">
            <div className="flex items-center justify-between">
              <h5 className="text-xs font-bold text-white uppercase tracking-wider">Saved Missions ({missions.length})</h5>
              <button
                onClick={fetchMissions}
                className="text-[11px] text-surface-400 hover:text-white flex items-center gap-1"
              >
                <RefreshCw className="w-3 h-3" /> Refresh
              </button>
            </div>
            {missions.length === 0 ? (
              <p className="text-xs text-surface-400">No production missions yet for this project.</p>
            ) : (
              <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                {missions.map((m) => (
                  <button
                    key={m.mission_id}
                    onClick={() => setActiveMission(m)}
                    className={`w-full text-left p-2.5 rounded-lg border text-xs transition-colors ${
                      activeMission?.mission_id === m.mission_id
                        ? "bg-brand-500/15 border-brand-500 text-white"
                        : "bg-surface-900 border-surface-800 text-surface-300 hover:border-surface-600"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold truncate">{m.creative_brief?.title || m.content_category}</span>
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-surface-800 text-brand-300 shrink-0">
                        {m.status}
                      </span>
                    </div>
                    <p className="text-[11px] text-surface-400 truncate mt-1">{m.user_instruction}</p>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Right 2 Cols: Live Persisted Mission Dashboard */}
        <div className="lg:col-span-2 space-y-4">
          {!activeMission ? (
            <div className="bg-surface-850 p-10 rounded-xl border border-surface-800 text-center space-y-2">
              <Film className="w-8 h-8 text-surface-500 mx-auto" />
              <h4 className="text-sm font-semibold text-white">No Active Production Mission Selected</h4>
              <p className="text-xs text-surface-400 max-w-md mx-auto">
                Enter one creative instruction on the left to create a durable CREATOR OS mission with StoryUniverse characters, scenes, Flow credit tracking, FFmpeg assembly, and Approval Center verification.
              </p>
            </div>
          ) : (
            <>
              {/* Mission Header + Real Progress + Control Bar */}
              <div className="bg-surface-850 p-5 rounded-xl border border-surface-800 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-brand-500/20 text-brand-300">
                        {activeMission.status}
                      </span>
                      <span className="px-2 py-0.5 rounded text-[10px] bg-surface-800 text-surface-300">
                        {activeMission.content_category}
                      </span>
                      <span className="px-2 py-0.5 rounded text-[10px] bg-surface-800 text-surface-300">
                        {activeMission.aspect_ratio} · {activeMission.language}
                      </span>
                    </div>
                    <h3 className="text-base font-bold text-white mt-2">
                      {activeMission.creative_brief?.title || "Autonomous Production Mission"}
                    </h3>
                    <p className="text-xs text-surface-400 mt-0.5">
                      Step: <span className="text-surface-200">{activeMission.current_step}</span> · Scenes Verified:{" "}
                      <span className="text-white font-semibold">
                        {importedCount}/{activeMission.scenes.length}
                      </span>
                    </p>
                  </div>

                  {/* Lifecycle Buttons */}
                  <div className="flex flex-wrap items-center gap-2">
                    {activeMission.status !== "PAUSED_FOR_USER" && !TERMINAL_STATUSES.has(activeMission.status) && (
                      <button
                        onClick={() =>
                          runPost("Pause Mission", `/api/v1/missions/${activeMission.mission_id}/pause`, {
                            reason: "Paused from Studio Mission Dashboard",
                          })
                        }
                        disabled={busyAction !== null}
                        className="px-3 py-1.5 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 text-amber-200 text-xs font-semibold flex items-center gap-1.5"
                      >
                        <Pause className="w-3.5 h-3.5" /> Pause
                      </button>
                    )}
                    {activeMission.status === "PAUSED_FOR_USER" && (
                      <button
                        onClick={() => runPost("Resume Mission", `/api/v1/missions/${activeMission.mission_id}/resume`)}
                        disabled={busyAction !== null}
                        className="px-3 py-1.5 rounded-lg bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-200 text-xs font-semibold flex items-center gap-1.5"
                      >
                        <Play className="w-3.5 h-3.5" /> Resume
                      </button>
                    )}
                    {allScenesImported && activeMission.status !== "COMPLETED" && (
                      <button
                        onClick={() =>
                          runPost("Assemble Final Video", `/api/v1/missions/${activeMission.mission_id}/assemble`, {
                            burn_subtitles: true,
                            verify_genuine_motion: true,
                          })
                        }
                        disabled={busyAction !== null}
                        className="px-3 py-1.5 rounded-lg bg-brand-500 hover:bg-brand-600 text-white text-xs font-semibold flex items-center gap-1.5"
                      >
                        <Sliders className="w-3.5 h-3.5" /> Assemble & Submit Approval
                      </button>
                    )}
                    {activeMission.status === "AWAITING_APPROVAL" && (
                      <button
                        onClick={() =>
                          runPost("Complete Mission", `/api/v1/missions/${activeMission.mission_id}/complete`)
                        }
                        disabled={busyAction !== null}
                        className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center gap-1.5"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" /> Finalize Mission
                      </button>
                    )}
                    {activeMission.final_output?.final_export_path && (
                      <button
                        onClick={async () => {
                          try {
                            const r = await fetch(`/api/v1/missions/${activeMission.mission_id}/export-zip`, {
                              headers: HEADERS,
                            });
                            if (!r.ok) throw new Error(`Export download failed (${r.status})`);
                            const blob = await r.blob();
                            const url = URL.createObjectURL(blob);
                            const a = document.createElement("a");
                            a.href = url;
                            a.download = `creator_os_mission_${activeMission.mission_id.slice(0, 8)}.zip`;
                            document.body.appendChild(a);
                            a.click();
                            a.remove();
                            URL.revokeObjectURL(url);
                          } catch (err: any) {
                            setActionError(err.message || "Export ZIP download failed");
                          }
                        }}
                        className="px-3 py-1.5 rounded-lg bg-surface-800 hover:bg-surface-700 text-white text-xs font-semibold flex items-center gap-1.5 border border-surface-700"
                      >
                        <Download className="w-3.5 h-3.5" /> Export Package
                      </button>
                    )}
                    {!TERMINAL_STATUSES.has(activeMission.status) && (
                      <button
                        onClick={() =>
                          runPost("Cancel Mission", `/api/v1/missions/${activeMission.mission_id}/cancel`, {
                            reason: "Cancelled by owner from Studio UI",
                          })
                        }
                        disabled={busyAction !== null}
                        className="px-3 py-1.5 rounded-lg bg-red-500/15 hover:bg-red-500/25 text-red-300 text-xs font-semibold flex items-center gap-1.5"
                      >
                        <XCircle className="w-3.5 h-3.5" /> Cancel
                      </button>
                    )}
                  </div>
                </div>

                {/* Persisted Progress Bar (Strict DB value - never fake) */}
                <div>
                  <div className="flex items-center justify-between text-[11px] text-surface-400 mb-1">
                    <span>Persisted Backend Progress</span>
                    <span className="font-mono text-white">{activeMission.progress_percent}%</span>
                  </div>
                  <div className="w-full h-2 bg-surface-900 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-brand-500 transition-all duration-300"
                      style={{ width: `${activeMission.progress_percent}%` }}
                    />
                  </div>
                </div>

                {activeMission.pause_reason && (
                  <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs flex items-start gap-2">
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                    <div>
                      <span className="font-semibold">Paused for Owner Action: </span>
                      {activeMission.pause_reason}
                    </div>
                  </div>
                )}

                {activeMission.error_message && (
                  <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-200 text-xs">
                    <strong>Error:</strong> {activeMission.error_message}
                  </div>
                )}

                {/* Flow Browser & Credit Telemetry */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                  <div className="p-3 rounded-lg bg-surface-900 border border-surface-800">
                    <div className="text-surface-400 flex items-center gap-1.5 mb-1">
                      <Globe className="w-3.5 h-3.5 text-brand-400" /> Flow Browser Session
                    </div>
                    <div className="font-semibold text-white">
                      {activeMission.browser_session.flow_account_status} ({activeMission.browser_session.browser_status})
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-surface-900 border border-surface-800">
                    <div className="text-surface-400 flex items-center gap-1.5 mb-1">
                      <Coins className="w-3.5 h-3.5 text-amber-400" /> Credit Guardrails
                    </div>
                    <div className="font-semibold text-white">
                      Used {activeMission.credits.credits_used} / Cap {activeMission.credits.max_credits_authorized}
                      {activeMission.credits.credit_allowance !== null
                        ? ` (Flow Bal: ${activeMission.credits.credit_allowance})`
                        : ""}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-surface-900 border border-surface-800">
                    <div className="text-surface-400 flex items-center gap-1.5 mb-1">
                      <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" /> Revisions & Approval
                    </div>
                    <div className="font-semibold text-white">
                      Rev {activeMission.revision_count}/{activeMission.max_revisions} ·{" "}
                      {activeMission.final_output.approval_status || "Pending Render"}
                    </div>
                  </div>
                </div>
              </div>

              {/* Character Consistency Library */}
              <div className="bg-surface-850 p-4 rounded-xl border border-surface-800 space-y-3">
                <h4 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                  <Users className="w-4 h-4 text-brand-400" /> Persistent StoryUniverse Characters ({activeMission.characters.length})
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  {activeMission.characters.map((ch) => (
                    <div key={ch.character_id} className="p-3 rounded-lg bg-surface-900 border border-surface-800 text-xs space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-white">{ch.name}</span>
                        <span className="text-[10px] text-brand-300">{ch.archetype}</span>
                      </div>
                      <p className="text-[11px] text-surface-300">{ch.appearance}</p>
                      <p className="text-[10px] text-surface-400">Wardrobe: {ch.clothing}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Scene Checkpoints Grid */}
              <div className="bg-surface-850 p-4 rounded-xl border border-surface-800 space-y-3">
                <h4 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                  <Film className="w-4 h-4 text-brand-400" /> Scene Checkpoints ({activeMission.scenes.length})
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {activeMission.scenes.map((sc) => (
                    <div key={sc.id} className="p-3 rounded-lg bg-surface-900 border border-surface-800 text-xs space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-white truncate">
                          Scene {sc.scene_number}: {sc.title}
                        </span>
                        <span className="px-1.5 py-0.5 rounded text-[10px] font-semibold bg-surface-800 text-brand-300 shrink-0">
                          {sc.status}
                        </span>
                      </div>
                      <p className="text-[11px] text-surface-300 line-clamp-2">{sc.generation_prompt}</p>
                      <div className="flex items-center justify-between text-[10px] text-surface-400">
                        <span>
                          {sc.selected_model || "Veo 3.1"} · {sc.duration_seconds}s · Attempts {sc.attempt_count}/{sc.max_attempts}
                        </span>
                        {sc.status !== "QA_PASSED" && sc.attempt_count < sc.max_attempts && (
                          <button
                            onClick={() =>
                              runPost(
                                `Retry Scene ${sc.scene_number}`,
                                `/api/v1/missions/${activeMission.mission_id}/scenes/${sc.scene_number}/retry`
                              )
                            }
                            className="text-brand-400 hover:text-brand-300 flex items-center gap-1 font-semibold"
                          >
                            <RotateCcw className="w-3 h-3" /> Retry Scene
                          </button>
                        )}
                      </div>
                      {sc.error_message && (
                        <p className="text-[10px] text-red-300">Error: {sc.error_message}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              {/* Preview Player, Audio/Editing Plan & QA Audit */}
              {activeMission.final_output?.render_version_id && (
                <div className="bg-surface-850 p-4 rounded-xl border border-surface-800 space-y-3">
                  <h4 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                    <FileCheck2 className="w-4 h-4 text-emerald-400" /> Verified Output & Approval Center Preview
                  </h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-start">
                    <video
                      controls
                      className="w-full rounded-lg border border-surface-700 bg-black max-h-72"
                      src={`/api/v1/render/versions/${activeMission.final_output.render_version_id}/stream?token=dev_session_token_bypass`}
                    />
                    <div className="text-xs space-y-2">
                      <div className="p-2.5 rounded-lg bg-surface-900 border border-surface-800">
                        <div className="text-surface-400">Approval Status (Section 20)</div>
                        <div className="text-white font-semibold mt-0.5">
                          {activeMission.final_output.approval_status} · ID: {activeMission.final_output.approval_request_id}
                        </div>
                      </div>
                      <div className="p-2.5 rounded-lg bg-surface-900 border border-surface-800">
                        <div className="text-surface-400">Critic & FFmpeg QA</div>
                        <div className="text-white font-semibold mt-0.5">
                          Score: {activeMission.final_output.creative_review?.overall_score ?? "N/A"} · Duration:{" "}
                          {activeMission.final_output.duration_seconds ?? "N/A"}s
                        </div>
                      </div>
                      <div className="p-2.5 rounded-lg bg-surface-900 border border-surface-800">
                        <div className="text-surface-400">Audio & Subtitles</div>
                        <div className="text-surface-200 mt-0.5">
                          Font: {activeMission.audio_plan?.subtitle_font || "Noto Sans Tamil"} ·{" "}
                          {activeMission.editing_plan?.default_transition || "crossfade"}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* Audit Trail */}
              {activeMission.audit_events.length > 0 && (
                <div className="bg-surface-850 p-4 rounded-xl border border-surface-800 space-y-2">
                  <h4 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                    <Clock className="w-4 h-4 text-surface-400" /> Audit & Transition Log
                  </h4>
                  <div className="max-h-36 overflow-y-auto space-y-1 text-[11px]">
                    {activeMission.audit_events.map((ev) => (
                      <div key={ev.id} className="flex items-center justify-between text-surface-300 border-b border-surface-800/60 pb-1">
                        <span>
                          <strong className="text-white">{ev.event_type}</strong>{" "}
                          {ev.to_status ? `→ ${ev.to_status}` : ""} ({ev.actor})
                        </span>
                        <span className="text-surface-500 font-mono">{ev.created_at?.slice(11, 19) || ""}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
