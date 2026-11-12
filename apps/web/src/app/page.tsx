"use client";

import React, { useEffect, useState } from "react";
import Sidebar, { ScreenId } from "@/components/Sidebar";
import Header from "@/components/Header";
import CreatorBrainCommand from "@/components/CreatorBrainCommand";
import ProjectList from "@/components/ProjectList";
import SystemStatusView from "@/components/SystemStatusView";
import SettingsView from "@/components/SettingsView";
import LongToShortsView from "@/components/LongToShortsView";
import AssetLibraryView from "@/components/AssetLibraryView";
import OriginalStudioView from "@/components/OriginalStudioView";
import ApprovalCenterView from "@/components/ApprovalCenterView";
import SocialAccountsView from "@/components/SocialAccountsView";
import PublishingCalendarView from "@/components/PublishingCalendarView";
import AudienceInboxView from "@/components/AudienceInboxView";
import type { Project, SystemHealth } from "@creator-os/shared-types";
import { ShieldCheck, Video, Scissors, Film, Clock, Sparkles } from "lucide-react";

export default function DashboardPage() {
  const [currentScreen, setCurrentScreen] = useState<ScreenId>("command_center");
  const [systemHealth, setSystemHealth] = useState<SystemHealth | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [loadingProjects, setLoadingProjects] = useState(true);
  const [pendingApprovalsCount, setPendingApprovalsCount] = useState<number>(0);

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
        pendingApprovalsCount={pendingApprovalsCount}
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

          {/* Stage 6: Professional Approval Center */}
          {currentScreen === "approval_center" && (
            <ApprovalCenterView
              projects={projects}
              onApprovalCountChange={setPendingApprovalsCount}
            />
          )}

          {currentScreen === "long_to_shorts" && (
            <LongToShortsView
              projects={projects.filter((p) => p.project_type === "LONG_TO_SHORTS" || true)}
            />
          )}

          {currentScreen === "asset_library" && (
            <AssetLibraryView projects={projects} />
          )}

          {(currentScreen === "original_studio" || currentScreen === "idea_studio") && (
            <OriginalStudioView projects={projects} />
          )}

          {currentScreen === "social_accounts" && <SocialAccountsView />}

          {currentScreen === "publishing_calendar" && <PublishingCalendarView />}

          {currentScreen === "audience_inbox" && <AudienceInboxView />}

          {/* For any other screen not explicitly covered */}
          {![
            "command_center",
            "ai_assistant",
            "system_monitor",
            "settings",
            "approval_center",
            "long_to_shorts",
            "original_studio",
            "idea_studio",
            "asset_library",
            "social_accounts",
            "publishing_calendar",
            "audience_inbox",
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
