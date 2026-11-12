"use client";

import React, { useState, useEffect } from "react";
import {
  Film,
  Sparkles,
  Sliders,
  Play,
  RotateCcw,
  CheckCircle2,
  AlertCircle,
  Clock,
  MessageSquare,
  Users,
  Layers,
  BookOpen,
  Award,
  Download,
  Scissors,
  Wand2,
} from "lucide-react";
import type { Project } from "@creator-os/shared-types";
import AutopilotMissionPanel from "./AutopilotMissionPanel";

interface Universe {
  id: string;
  name: string;
  genre: string;
  description: string;
}

interface Character {
  id: string;
  name: string;
  archetype: string;
  species_or_type: string;
  appearance_description: string;
  visual_seed: number;
}

interface Concept {
  id: string;
  title: string;
  premise: string;
  category: string;
  primary_emotion: string;
  alternatives_json: any[];
  status: string;
}

interface ProductionResult {
  job_id: string;
  status: string;
  pipeline_type: string;
  concept_title: string;
  storyboard_count: number;
  output_mp4_path: string;
  qa_status: string;
  critic_overall_score: number;
  critic_verdict: string;
  rendered_version_id: string;
  rendered_version_number: number;
  execution_time_seconds: number;
}

interface OriginalStudioProps {
  projects: Project[];
}

export default function OriginalStudioView({ projects }: OriginalStudioProps) {
  const [selectedProjectId, setSelectedProjectId] = useState<string>(
    projects.length > 0 ? projects[0].id : ""
  );

  const [activeTab, setActiveTab] = useState<"autopilot" | "pipeline" | "universe" | "concepts">("autopilot");

  // Production Execution States
  const [promptDirection, setPromptDirection] = useState<string>(
    "A funny misadventure between a talking mango and a wise coconut"
  );
  const [selectedLanguage, setSelectedLanguage] = useState<string>("ta-en");
  const [isRunningPipeline, setIsRunningPipeline] = useState<boolean>(false);
  const [pipelineProgress, setPipelineProgress] = useState<number>(0);
  const [pipelineStage, setPipelineStage] = useState<string>("");
  const [pipelineResult, setPipelineResult] = useState<ProductionResult | null>(null);
  const [pipelineError, setPipelineError] = useState<string | null>(null);

  // Universe & Characters States
  const [universes, setUniverses] = useState<Universe[]>([]);
  const [selectedUniverseId, setSelectedUniverseId] = useState<string>("");
  const [characters, setCharacters] = useState<Character[]>([]);
  const [newCharName, setNewCharName] = useState("");
  const [newCharArchetype, setNewCharArchetype] = useState("Protagonist");
  const [newCharDesc, setNewCharDesc] = useState("");

  // Concepts States
  const [concepts, setConcepts] = useState<Concept[]>([]);

  useEffect(() => {
    if (selectedProjectId) {
      fetchUniverses();
      fetchConcepts();
    }
  }, [selectedProjectId]);

  useEffect(() => {
    if (selectedUniverseId) {
      fetchCharacters(selectedUniverseId);
    } else {
      setCharacters([]);
    }
  }, [selectedUniverseId]);

  const fetchUniverses = async () => {
    try {
      const res = await fetch(`/api/v1/creative/universes/${selectedProjectId}`, {
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (res.ok) {
        const data = await res.json();
        setUniverses(data);
        if (data.length > 0 && !selectedUniverseId) {
          setSelectedUniverseId(data[0].id);
        }
      }
    } catch (e) {
      console.warn("Failed to load universes", e);
    }
  };

  const fetchCharacters = async (uId: string) => {
    try {
      const res = await fetch(`/api/v1/creative/characters/${uId}`, {
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (res.ok) {
        const data = await res.json();
        setCharacters(data);
      }
    } catch (e) {
      console.warn("Failed to load characters", e);
    }
  };

  const fetchConcepts = async () => {
    try {
      const res = await fetch(`/api/v1/creative/concepts/${selectedProjectId}`, {
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (res.ok) {
        const data = await res.json();
        setConcepts(data);
      }
    } catch (e) {
      console.warn("Failed to load concepts", e);
    }
  };

  const handleLaunchPipeline = async () => {
    if (!selectedProjectId) return;
    setIsRunningPipeline(true);
    setPipelineError(null);
    setPipelineResult(null);
    setPipelineProgress(10);
    setPipelineStage("Executing production pipeline on CREATOR OS backend...");

    try {
      const res = await fetch("/api/v1/creative/production/start-animation", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass",
        },
        body: JSON.stringify({
          project_id: selectedProjectId,
          creative_direction: promptDirection,
          language: selectedLanguage,
          budget_limit_usd: 5.0,
        }),
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Production pipeline execution failed");
      }

      const result: ProductionResult = await res.json();
      setPipelineProgress(100);
      setPipelineStage("Completed! Immutable version rendered and verified.");
      setPipelineResult(result);
      fetchConcepts();
      fetchUniverses();
    } catch (e: any) {
      setPipelineError(e.message || "Failed to execute autonomous animation pipeline");
    } finally {
      setIsRunningPipeline(false);
    }
  };

  const handleAddCharacter = async () => {
    if (!selectedUniverseId || !newCharName) return;
    try {
      const res = await fetch("/api/v1/creative/characters", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass",
        },
        body: JSON.stringify({
          universe_id: selectedUniverseId,
          name: newCharName,
          archetype: newCharArchetype,
          species_or_type: "TALKING_FRUIT",
          appearance_description: newCharDesc || "Expressive cartoon character",
          visual_seed: Math.floor(Math.random() * 900) + 100,
        }),
      });
      if (res.ok) {
        setNewCharName("");
        setNewCharDesc("");
        fetchCharacters(selectedUniverseId);
      }
    } catch (e) {
      console.error(e);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-surface-850 p-6 rounded-xl border border-surface-800 shadow-md">
        <div>
          <div className="flex items-center gap-2">
            <Wand2 className="w-5 h-5 text-brand-500" />
            <h2 className="text-xl font-bold text-white">Original Animation & Creative Intelligence Studio</h2>
          </div>
          <p className="text-xs text-surface-400 mt-1">
            Autonomous entertainment production: Idea discovery, psychological arcs, character bibles, genuine animation, and FFmpeg rendering.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <label className="text-xs text-surface-400 font-medium">Project:</label>
          <select
            value={selectedProjectId}
            onChange={(e) => setSelectedProjectId(e.target.value)}
            className="bg-surface-800 border border-surface-700 text-white text-xs rounded-lg px-3 py-2 outline-none focus:border-brand-500"
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.project_type})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap items-center gap-2 border-b border-surface-800 pb-3">
        <button
          onClick={() => setActiveTab("autopilot")}
          className={`px-4 py-2 text-xs font-semibold rounded-lg transition-colors flex items-center gap-2 ${
            activeTab === "autopilot"
              ? "bg-brand-500 text-white"
              : "bg-surface-850 text-surface-400 hover:text-white"
          }`}
        >
          <Sparkles className="w-3.5 h-3.5" />
          Autopilot Missions (Flow & FFmpeg)
        </button>

        <button
          onClick={() => setActiveTab("pipeline")}
          className={`px-4 py-2 text-xs font-semibold rounded-lg transition-colors flex items-center gap-2 ${
            activeTab === "pipeline"
              ? "bg-brand-500 text-white"
              : "bg-surface-850 text-surface-400 hover:text-white"
          }`}
        >
          <Play className="w-3.5 h-3.5" />
          Classic Animation Pipeline
        </button>

        <button
          onClick={() => setActiveTab("universe")}
          className={`px-4 py-2 text-xs font-semibold rounded-lg transition-colors flex items-center gap-2 ${
            activeTab === "universe"
              ? "bg-brand-500 text-white"
              : "bg-surface-850 text-surface-400 hover:text-white"
          }`}
        >
          <BookOpen className="w-3.5 h-3.5" />
          Story Universe & Characters ({universes.length})
        </button>

        <button
          onClick={() => setActiveTab("concepts")}
          className={`px-4 py-2 text-xs font-semibold rounded-lg transition-colors flex items-center gap-2 ${
            activeTab === "concepts"
              ? "bg-brand-500 text-white"
              : "bg-surface-850 text-surface-400 hover:text-white"
          }`}
        >
          <Sparkles className="w-3.5 h-3.5" />
          Creative Concepts ({concepts.length})
        </button>
      </div>

      {/* Tab 0: Unified Autopilot Missions */}
      {activeTab === "autopilot" && (
        <AutopilotMissionPanel projectId={selectedProjectId} />
      )}

      {/* Tab 1: Autonomous Production Pipeline */}
      {activeTab === "pipeline" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Controls Column */}
          <div className="lg:col-span-1 space-y-4">
            <div className="bg-surface-850 p-5 rounded-xl border border-surface-800 space-y-4">
              <h4 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                <Wand2 className="w-4 h-4 text-brand-400" />
                Creative Direction
              </h4>

              <div>
                <label className="text-[10px] text-surface-400 block mb-1 font-medium">
                  Creative Premise / Idea Direction
                </label>
                <textarea
                  value={promptDirection}
                  onChange={(e) => setPromptDirection(e.target.value)}
                  rows={3}
                  className="w-full bg-surface-900 border border-surface-700 rounded-lg p-2.5 text-xs text-white outline-none focus:border-brand-500"
                  placeholder="Enter a creative prompt (e.g. Talking mango avoids getting blended)"
                />
              </div>

              <div>
                <label className="text-[10px] text-surface-400 block mb-1 font-medium">Language Profile</label>
                <select
                  value={selectedLanguage}
                  onChange={(e) => setSelectedLanguage(e.target.value)}
                  className="w-full bg-surface-900 border border-surface-700 rounded-lg p-2 text-xs text-white outline-none focus:border-brand-500"
                >
                  <option value="ta-en">Tanglish (Code-Switched Entertainment)</option>
                  <option value="ta">Tamil (Pure Unicode Dialogue)</option>
                  <option value="en">English (Global Entertainment)</option>
                </select>
              </div>

              <button
                onClick={handleLaunchPipeline}
                disabled={isRunningPipeline || !promptDirection}
                className="w-full py-2.5 bg-brand-500 hover:bg-brand-600 disabled:opacity-50 text-white font-semibold text-xs rounded-lg transition-colors flex items-center justify-center gap-2 shadow-md"
              >
                <Play className="w-3.5 h-3.5" />
                {isRunningPipeline ? "Autonomous Pipeline Running..." : "Launch Autonomous Animation Pipeline"}
              </button>
            </div>

            {/* Pipeline Progress Indicator */}
            {isRunningPipeline && (
              <div className="bg-brand-500/10 border border-brand-500/20 p-4 rounded-xl space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-brand-400">{pipelineStage}</span>
                  <span className="font-mono text-brand-300 font-bold">{pipelineProgress}%</span>
                </div>
                <div className="w-full bg-surface-900 rounded-full h-2 overflow-hidden">
                  <div
                    className="bg-brand-500 h-2 rounded-full transition-all duration-300"
                    style={{ width: `${pipelineProgress}%` }}
                  />
                </div>
              </div>
            )}

            {pipelineError && (
              <div className="p-3 bg-red-500/10 border border-red-500/20 text-red-400 rounded-lg text-xs flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{pipelineError}</span>
              </div>
            )}
          </div>

          {/* Results Column */}
          <div className="lg:col-span-2 space-y-4">
            {pipelineResult ? (
              <div className="bg-surface-850 p-6 rounded-xl border border-surface-800 space-y-5">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-surface-800 pb-4">
                  <div>
                    <span className="text-[10px] text-brand-400 font-mono font-bold uppercase tracking-wider block">
                      Autonomous Production Complete
                    </span>
                    <h3 className="text-base font-bold text-white mt-0.5">{pipelineResult.concept_title}</h3>
                  </div>

                  <div className="flex items-center gap-2">
                    <span className="text-xs px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 font-medium flex items-center gap-1">
                      <CheckCircle2 className="w-3 h-3" />
                      QA: {pipelineResult.qa_status}
                    </span>
                    <span className="text-xs px-2.5 py-1 rounded-full bg-purple-500/10 text-purple-400 border border-purple-500/20 font-medium">
                      Critic Score: {pipelineResult.critic_overall_score}/100
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                  {/* Video Player */}
                  <div className="bg-black rounded-xl overflow-hidden aspect-[9/16] max-h-[380px] mx-auto flex items-center justify-center">
                    <video
                      controls
                      src={`/api/v1/render/versions/${pipelineResult.rendered_version_id}/stream`}
                      className="w-full h-full object-contain"
                    />
                  </div>

                  {/* Metadata Specs */}
                  <div className="space-y-3">
                    <div className="bg-surface-900 p-3 rounded-lg border border-surface-800 text-xs space-y-2">
                      <span className="text-[10px] text-surface-400 uppercase font-semibold block">Production Specs</span>
                      <div className="grid grid-cols-2 gap-2 text-surface-300">
                        <div>
                          <span className="text-[10px] text-surface-500 block">Storyboards:</span>
                          <span className="font-bold text-white">{pipelineResult.storyboard_count} scenes</span>
                        </div>
                        <div>
                          <span className="text-[10px] text-surface-500 block">Render Revision:</span>
                          <span className="font-bold text-white">v{pipelineResult.rendered_version_number} (Immutable)</span>
                        </div>
                        <div>
                          <span className="text-[10px] text-surface-500 block">Critic Verdict:</span>
                          <span className="font-bold text-emerald-400">{pipelineResult.critic_verdict}</span>
                        </div>
                        <div>
                          <span className="text-[10px] text-surface-500 block">Execution Time:</span>
                          <span className="font-bold text-white">{pipelineResult.execution_time_seconds}s</span>
                        </div>
                      </div>
                    </div>

                    <a
                      href={`/api/v1/render/versions/${pipelineResult.rendered_version_id}/download`}
                      download
                      className="w-full py-2 bg-brand-500 hover:bg-brand-600 text-white font-medium text-xs rounded-lg transition-colors flex items-center justify-center gap-1.5 shadow-sm"
                    >
                      <Download className="w-3.5 h-3.5" />
                      Download Rendered MP4
                    </a>
                  </div>
                </div>
              </div>
            ) : (
              <div className="bg-surface-850 p-12 rounded-xl border border-surface-800 text-center flex flex-col items-center justify-center min-h-[320px]">
                <Film className="w-12 h-12 text-surface-600 mb-3" />
                <h4 className="text-sm font-bold text-white">No Active Autonomous Render</h4>
                <p className="text-xs text-surface-400 max-w-sm mt-1">
                  Click &lsquo;Launch Autonomous Animation Pipeline&rsquo; to execute genuine end-to-end production: idea formulation, character generation, scene animation, and FFmpeg 9:16 rendering.
                </p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Tab 2: Story Universe & Characters */}
      {activeTab === "universe" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="bg-surface-850 p-5 rounded-xl border border-surface-800 space-y-4">
            <h4 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
              <Users className="w-4 h-4 text-brand-400" />
              Add Character to Universe
            </h4>

            <div>
              <label className="text-[10px] text-surface-400 block mb-1">Character Name</label>
              <input
                type="text"
                value={newCharName}
                onChange={(e) => setNewCharName(e.target.value)}
                className="w-full bg-surface-900 border border-surface-700 rounded-lg p-2 text-xs text-white outline-none"
                placeholder="e.g. Manga"
              />
            </div>

            <div>
              <label className="text-[10px] text-surface-400 block mb-1">Archetype</label>
              <input
                type="text"
                value={newCharArchetype}
                onChange={(e) => setNewCharArchetype(e.target.value)}
                className="w-full bg-surface-900 border border-surface-700 rounded-lg p-2 text-xs text-white outline-none"
                placeholder="e.g. Energetic Optimist"
              />
            </div>

            <div>
              <label className="text-[10px] text-surface-400 block mb-1">Visual Appearance</label>
              <textarea
                value={newCharDesc}
                onChange={(e) => setNewCharDesc(e.target.value)}
                rows={2}
                className="w-full bg-surface-900 border border-surface-700 rounded-lg p-2 text-xs text-white outline-none"
                placeholder="Yellow ripe mango with expressive cartoon eyes"
              />
            </div>

            <button
              onClick={handleAddCharacter}
              disabled={!newCharName || !selectedUniverseId}
              className="w-full py-2 bg-brand-500 hover:bg-brand-600 text-white font-medium text-xs rounded-lg transition-colors"
            >
              Add Character
            </button>
          </div>

          <div className="lg:col-span-2 space-y-4">
            <h4 className="text-xs font-bold text-white uppercase tracking-wider">
              Character Bible ({characters.length} Registered)
            </h4>

            {characters.length === 0 ? (
              <div className="p-8 bg-surface-850 rounded-xl border border-surface-800 text-center text-xs text-surface-400">
                No characters registered in this universe yet. Add characters or run the autonomous pipeline.
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {characters.map((c) => (
                  <div key={c.id} className="bg-surface-850 p-4 rounded-xl border border-surface-800 space-y-2">
                    <div className="flex items-center justify-between">
                      <h5 className="text-sm font-bold text-white">{c.name}</h5>
                      <span className="text-[10px] font-mono text-brand-400 bg-brand-500/10 px-2 py-0.5 rounded">
                        Seed #{c.visual_seed}
                      </span>
                    </div>
                    <span className="text-[11px] text-surface-400 block font-medium">{c.archetype} ({c.species_or_type})</span>
                    <p className="text-xs text-surface-300">{c.appearance_description}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Tab 3: Creative Concepts */}
      {activeTab === "concepts" && (
        <div className="space-y-4">
          <h4 className="text-xs font-bold text-white uppercase tracking-wider">
            Discovered Concepts ({concepts.length})
          </h4>

          {concepts.length === 0 ? (
            <div className="p-8 bg-surface-850 rounded-xl border border-surface-800 text-center text-xs text-surface-400">
              No concepts generated yet. Launch the autonomous pipeline to formulate original concepts.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {concepts.map((c) => (
                <div key={c.id} className="bg-surface-850 p-5 rounded-xl border border-surface-800 space-y-3">
                  <div className="flex items-center justify-between">
                    <h5 className="text-sm font-bold text-white">{c.title}</h5>
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-brand-500/10 text-brand-400 uppercase">
                      {c.category}
                    </span>
                  </div>
                  <p className="text-xs text-surface-300">{c.premise}</p>
                  <div className="text-[11px] text-surface-400 font-mono">
                    Target Emotion: <span className="text-amber-400 font-bold">{c.primary_emotion}</span>
                  </div>
                  {c.alternatives_json && (
                    <div className="pt-2 border-t border-surface-800 text-[11px] text-surface-400 space-y-1">
                      <span className="font-semibold text-white block">Alternative Creative Treatments:</span>
                      {c.alternatives_json.map((alt: any, idx: number) => (
                        <div key={idx} className="truncate">
                          • <span className="text-brand-300">{alt.treatment_name}:</span> {alt.logline}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
