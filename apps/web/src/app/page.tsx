"use client";

import React, { useEffect, useState } from "react";
import Sidebar, { ScreenId } from "@/components/Sidebar";
import Header from "@/components/Header";
import CreatorBrainCommand from "@/components/CreatorBrainCommand";
import ProjectList from "@/components/ProjectList";
import SystemStatusView from "@/components/SystemStatusView";
import SettingsView from "@/components/SettingsView";
import type { Project, SystemHealth } from "@creator-os/shared-types";
import { ShieldCheck, Video, Scissors, Film, Clock, Sparkles } from "lucide-react";

export default function DashboardPage() {
  const [currentScreen, setCurrentScreen] = useState<ScreenId>("command_center");
  const [systemHealth, setSystemHealth] = useState<SystemHealth | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [loadingProjects, setLoadingProjects] = useState(true);

  const fetchHealth = async () => {
    try {
      const res = await fetch("/api/v1/health");
      if (res.ok) {
        const data = await res.json();
        setSystemHealth(data);
      }
    } catch (e) {
      console.warn("Backend not yet responding on /api/v1/health");
    }
  };

  const fetchProjects = async () => {
    setLoadingProjects(true);
    try {
      const res = await fetch("/api/v1/projects", {
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (res.ok) {
        const data = await res.json();
        setProjects(data);
      }
    } catch (e) {
      console.warn("Could not fetch projects list");
    } finally {
      setLoadingProjects(false);
    }
  };

  useEffect(() => {
    fetchHealth();
    fetchProjects();
    const interval = setInterval(fetchHealth, 15000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="flex h-screen overflow-hidden bg-surface-900">
      {/* Sidebar Navigation */}
      <Sidebar
        currentScreen={currentScreen}
        onSelectScreen={setCurrentScreen}
        pendingApprovalsCount={0}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <Header
          systemHealth={systemHealth}
          ownerName="Master Creator"
          onRefreshHealth={fetchHealth}
        />

        <main className="flex-1 overflow-y-auto p-6 space-y-6">
          {currentScreen === "command_center" && (
            <>
              {/* Creator Brain Natural Language Handler */}
              <CreatorBrainCommand onPlanCreated={() => fetchProjects()} />

              {/* Persisted Production Projects */}
              <ProjectList
                projects={projects}
                loading={loadingProjects}
                onRefresh={fetchProjects}
                onProjectCreated={(newP) => setProjects([newP, ...projects])}
              />
            </>
          )}

          {currentScreen === "ai_assistant" && (
            <CreatorBrainCommand onPlanCreated={() => fetchProjects()} />
          )}

          {currentScreen === "system_monitor" && <SystemStatusView />}

          {currentScreen === "settings" && <SettingsView />}

          {/* Dedicated Dedicated Placeholders for Future Stages */}
          {currentScreen === "approval_center" && (
            <div className="bg-surface-850 rounded-xl border border-surface-800 p-8 text-center max-w-xl mx-auto shadow-xl">
              <ShieldCheck className="w-12 h-12 text-brand-500 mx-auto mb-3" />
              <h3 className="text-base font-bold text-white">Approval Center</h3>
              <p className="text-xs text-gray-400 mt-2 leading-relaxed">
                Stage 6 Gate. Approvals bind cryptographically to the exact rendered video hash,
                metadata package, and destination schedule. No automated upload can occur without explicit
                unrevoked approval.
              </p>
              <div className="mt-4 p-3 bg-surface-900 rounded-lg text-xs text-gray-400 font-mono">
                Queue Status: 0 Pending Approvals (Stage 6 In Progress)
              </div>
            </div>
          )}

          {currentScreen === "long_to_shorts" && (
            <div className="bg-surface-850 rounded-xl border border-surface-800 p-8 text-center max-w-xl mx-auto shadow-xl">
              <Scissors className="w-12 h-12 text-brand-500 mx-auto mb-3" />
              <h3 className="text-base font-bold text-white">Long-to-Shorts Processing Studio</h3>
              <p className="text-xs text-gray-400 mt-2 leading-relaxed">
                Stage 2 & 3. Accepts long-form videos up to 2 hours, performs resumable upload, extracts
                transcripts, detects scene boundaries, and generates ranked candidate highlights.
              </p>
              <div className="mt-4 flex justify-center gap-3">
                <button
                  onClick={() => setCurrentScreen("command_center")}
                  className="px-4 py-2 bg-brand-600 hover:bg-brand-500 text-white rounded-lg text-xs font-semibold"
                >
                  Create Repurposing Project
                </button>
              </div>
            </div>
          )}

          {currentScreen === "original_studio" && (
            <div className="bg-surface-850 rounded-xl border border-surface-800 p-8 text-center max-w-xl mx-auto shadow-xl">
              <Video className="w-12 h-12 text-brand-500 mx-auto mb-3" />
              <h3 className="text-base font-bold text-white">Original Video Creation Studio</h3>
              <p className="text-xs text-gray-400 mt-2 leading-relaxed">
                Stage 5. Generates bilingual Tamil, English, and Tanglish original entertainment videos
                from brief to script, voiceover, storyboard, visual assets, and vertical 9:16 rendering.
              </p>
              <div className="mt-4 flex justify-center gap-3">
                <button
                  onClick={() => setCurrentScreen("command_center")}
                  className="px-4 py-2 bg-brand-600 hover:bg-brand-500 text-white rounded-lg text-xs font-semibold"
                >
                  Open Creator Brain Command
                </button>
              </div>
            </div>
          )}

          {/* For any other screen not explicitly covered */}
          {![
            "command_center",
            "ai_assistant",
            "system_monitor",
            "settings",
            "approval_center",
            "long_to_shorts",
            "original_studio",
          ].includes(currentScreen) && (
            <div className="bg-surface-850 rounded-xl border border-surface-800 p-8 text-center max-w-xl mx-auto shadow-xl">
              <Sparkles className="w-10 h-10 text-gray-500 mx-auto mb-3" />
              <h3 className="text-sm font-bold text-white capitalize">
                {currentScreen.replace("_", " ")}
              </h3>
              <p className="text-xs text-gray-400 mt-2">
                This production module will activate in accordance with the implementation roadmap.
              </p>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
