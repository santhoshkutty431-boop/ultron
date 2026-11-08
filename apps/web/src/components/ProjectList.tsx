"use client";

import React, { useState } from "react";
import { Plus, Video, Scissors, FolderOpen, Clock, Globe } from "lucide-react";
import type { Project } from "@creator-os/shared-types";

interface ProjectListProps {
  projects: Project[];
  loading: boolean;
  onRefresh: () => void;
  onProjectCreated: (project: Project) => void;
}

export default function ProjectList({
  projects,
  loading,
  onRefresh,
  onProjectCreated,
}: ProjectListProps) {
  const [modalOpen, setModalOpen] = useState(false);
  const [name, setName] = useState("");
  const [projectType, setProjectType] = useState<"ORIGINAL_CREATION" | "LONG_TO_SHORTS">(
    "ORIGINAL_CREATION"
  );
  const [language, setLanguage] = useState("ta-en");
  const [duration, setDuration] = useState(45);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || creating) return;

    setCreating(true);
    setError(null);

    try {
      const res = await fetch("/api/v1/projects", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass",
        },
        body: JSON.stringify({
          name: name.trim(),
          project_type: projectType,
          language,
          target_duration_seconds: duration,
          target_aspect_ratio: "9:16",
          burned_captions: true,
        }),
      });

      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to create project");
      }

      const createdProject: Project = await res.json();
      onProjectCreated(createdProject);
      setName("");
      setModalOpen(false);
      onRefresh();
    } catch (err: any) {
      setError(err.message || "Could not save project to database.");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="bg-surface-850 rounded-xl border border-surface-800 p-6 shadow-xl">
      <div className="flex items-center justify-between pb-4 border-b border-surface-800">
        <div>
          <h2 className="text-sm font-bold text-white">Production Projects</h2>
          <p className="text-xs text-gray-400">
            Durable database records across Original Creations and Long-to-Shorts pipelines
          </p>
        </div>
        <button
          onClick={() => setModalOpen(true)}
          className="px-3 py-1.5 bg-brand-600 hover:bg-brand-500 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 transition shadow-lg shadow-brand-600/20"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>New Project</span>
        </button>
      </div>

      {/* Projects Grid / Empty State */}
      {loading ? (
        <div className="py-12 flex justify-center items-center">
          <span className="w-6 h-6 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
        </div>
      ) : projects.length === 0 ? (
        <div className="py-12 text-center text-gray-500 text-xs">
          <FolderOpen className="w-8 h-8 mx-auto text-gray-600 mb-2" />
          <p className="font-semibold text-gray-400">No active projects found</p>
          <p className="mt-1">Create your first project or run a Creator Brain command above.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mt-4">
          {projects.map((p) => {
            const isOriginal = p.project_type === "ORIGINAL_CREATION";
            return (
              <div
                key={p.id}
                className="bg-surface-900 border border-surface-800 hover:border-surface-700 rounded-lg p-4 transition group"
              >
                <div className="flex items-start justify-between">
                  <div className="p-2 rounded bg-surface-800 text-brand-400 group-hover:bg-brand-600/20 transition">
                    {isOriginal ? <Video className="w-4 h-4" /> : <Scissors className="w-4 h-4" />}
                  </div>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-surface-800 text-gray-300 border border-surface-700">
                    {p.status}
                  </span>
                </div>

                <h3 className="font-semibold text-gray-100 text-xs mt-3 truncate">{p.name}</h3>

                <div className="mt-4 pt-3 border-t border-surface-800/80 flex items-center justify-between text-[11px] text-gray-400">
                  <div className="flex items-center gap-1">
                    <Globe className="w-3 h-3 text-gray-500" />
                    <span>{p.language}</span>
                  </div>
                  {p.settings && (
                    <div className="flex items-center gap-1">
                      <Clock className="w-3 h-3 text-gray-500" />
                      <span>{p.settings.target_duration_seconds}s (9:16)</span>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* New Project Modal */}
      {modalOpen && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-surface-850 border border-surface-700 rounded-xl p-6 w-full max-w-md shadow-2xl">
            <h3 className="text-sm font-bold text-white mb-4">Create Production Project</h3>

            {error && (
              <div className="mb-4 p-3 rounded bg-red-950/60 border border-red-800 text-xs text-red-200">
                {error}
              </div>
            )}

            <form onSubmit={handleCreate} className="space-y-4 text-xs">
              <div>
                <label className="block text-gray-400 mb-1 font-medium">Project Name</label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Tamil Comedy Series Vol 1"
                  className="w-full bg-surface-900 border border-surface-700 rounded-lg p-2.5 text-gray-100 focus:outline-none focus:border-brand-500"
                />
              </div>

              <div>
                <label className="block text-gray-400 mb-1 font-medium">Pipeline Type</label>
                <select
                  value={projectType}
                  onChange={(e) => setProjectType(e.target.value as any)}
                  className="w-full bg-surface-900 border border-surface-700 rounded-lg p-2.5 text-gray-100 focus:outline-none focus:border-brand-500"
                >
                  <option value="ORIGINAL_CREATION">Original AI Video Creation</option>
                  <option value="LONG_TO_SHORTS">Long Video Repurposing to Shorts</option>
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-gray-400 mb-1 font-medium">Primary Language</label>
                  <select
                    value={language}
                    onChange={(e) => setLanguage(e.target.value)}
                    className="w-full bg-surface-900 border border-surface-700 rounded-lg p-2.5 text-gray-100 focus:outline-none focus:border-brand-500"
                  >
                    <option value="ta-en">Tamil-English (Tanglish)</option>
                    <option value="ta">Tamil (தமிழ்)</option>
                    <option value="en">English</option>
                  </select>
                </div>

                <div>
                  <label className="block text-gray-400 mb-1 font-medium">Target Duration</label>
                  <input
                    type="number"
                    min={5}
                    max={180}
                    value={duration}
                    onChange={(e) => setDuration(parseInt(e.target.value) || 45)}
                    className="w-full bg-surface-900 border border-surface-700 rounded-lg p-2.5 text-gray-100 focus:outline-none focus:border-brand-500"
                  />
                </div>
              </div>

              <div className="pt-4 flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="px-4 py-2 bg-surface-800 hover:bg-surface-700 text-gray-300 rounded-lg"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating || !name.trim()}
                  className="px-4 py-2 bg-brand-600 hover:bg-brand-500 text-white font-semibold rounded-lg shadow-lg shadow-brand-600/30"
                >
                  {creating ? "Creating..." : "Create Project"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
