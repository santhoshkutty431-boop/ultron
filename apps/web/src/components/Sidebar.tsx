"use client";

import React from "react";
import {
  LayoutDashboard,
  Bot,
  Lightbulb,
  Video,
  Scissors,
  Sliders,
  FolderArchive,
  ShieldCheck,
  Calendar,
  Share2,
  MessageSquare,
  BarChart3,
  Sparkles,
  DollarSign,
  Activity,
  Settings,
  Plug,
  Wrench,
  Cpu,
  Zap,
  GitBranch,
  Brain,
  Crown,
  Server,
} from "lucide-react";

export type ScreenId =
  | "jarvis"
  | "command_center"
  | "ai_assistant"
  | "connectors"
  | "skills"
  | "models"
  | "idea_studio"
  | "original_studio"
  | "long_to_shorts"
  | "editor"
  | "asset_library"
  | "approval_center"
  | "action_approvals"
  | "publishing_calendar"
  | "social_accounts"
  | "audience_inbox"
  | "analytics"
  | "brand_brain"
  | "cost_usage"
  | "system_monitor"
  | "settings"
  | "ultron-core"
  | "build-sim"
  | "agent-runtime"
  | "memory-system"
  | "agent-kingdom"
  | "universal-access"
  | "skill-kingdom";

interface SidebarProps {
  currentScreen: ScreenId;
  onSelectScreen: (screen: ScreenId) => void;
  pendingApprovalsCount?: number;
}

interface NavItem {
  id: ScreenId;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
  isApproval?: boolean;
}

export const NAV_ITEMS: NavItem[] = [
  { id: "jarvis", label: "ULTRON Assistant", icon: Bot, badge: "V1.0" },
  { id: "command_center", label: "Command Centre", icon: LayoutDashboard, badge: "Stage 13" },
  { id: "ai_assistant", label: "AI Assistant (Brain)", icon: Bot, badge: "Core" },
  { id: "idea_studio", label: "Idea Studio", icon: Lightbulb },
  { id: "original_studio", label: "Original Studio", icon: Video },
  { id: "long_to_shorts", label: "Long-to-Shorts", icon: Scissors },
  { id: "editor", label: "Video Editor", icon: Sliders },
  { id: "asset_library", label: "Asset Library", icon: FolderArchive },
  { id: "approval_center", label: "Approval Center", icon: ShieldCheck, isApproval: true },
  { id: "action_approvals", label: "Action Inbox", icon: ShieldCheck },
  { id: "publishing_calendar", label: "Publish Calendar", icon: Calendar },
  { id: "social_accounts", label: "Social Accounts", icon: Share2 },
  { id: "connectors", label: "Connectors Hub", icon: Plug, badge: "Hub" },
  { id: "skills", label: "Ultron Skills", icon: Wrench, badge: "51" },
  { id: "models", label: "Model Intelligence", icon: Cpu, badge: "Stage 5" },
  { id: "ultron-core", label: "ULTRON Core", icon: Zap, badge: "Stage 6" },
  { id: "agent-runtime", label: "Agent Runtime", icon: GitBranch, badge: "Stage 7" },
  { id: "memory-system", label: "Memory & Knowledge", icon: Brain, badge: "Stage 8" },
  { id: "agent-kingdom", label: "Agent Kingdom", icon: Crown, badge: "Stage 9" },
  { id: "universal-access", label: "Universal Access", icon: Server, badge: "Stage 10" },
  { id: "skill-kingdom", label: "Skill Kingdom", icon: Sparkles, badge: "Stage 11" },
  { id: "build-sim", label: "Build Simulator", icon: Activity, badge: "New" },
  { id: "audience_inbox", label: "Audience Inbox", icon: MessageSquare, badge: "New" },
  { id: "analytics", label: "Analytics", icon: BarChart3 },
  { id: "brand_brain", label: "Brand Brain", icon: Sparkles },
  { id: "cost_usage", label: "Cost & Usage", icon: DollarSign },
  { id: "system_monitor", label: "System Monitor", icon: Activity },
  { id: "settings", label: "Settings", icon: Settings },
];

export default function Sidebar({
  currentScreen,
  onSelectScreen,
  pendingApprovalsCount = 0,
}: SidebarProps) {
  return (
    <aside className="w-64 bg-surface-850 border-r border-surface-800 flex flex-col h-screen select-none">
      {/* Brand Header */}
      <div className="h-16 flex items-center px-6 border-b border-surface-800 gap-3">
        <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-brand-600 to-indigo-500 flex items-center justify-center font-bold text-white shadow-lg shadow-brand-500/20">
          U
        </div>
        <div>
          <h1 className="font-bold text-white text-base tracking-tight leading-none">ULTRON</h1>
          <span className="text-[10px] text-gray-400 uppercase tracking-widest font-medium">Bilingual Core</span>
        </div>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = currentScreen === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onSelectScreen(item.id as ScreenId)}
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-xs font-medium transition-all ${
                isActive
                  ? "bg-brand-600/20 text-brand-500 border border-brand-500/30"
                  : "text-gray-400 hover:text-gray-200 hover:bg-surface-800/60"
              }`}
            >
              <Icon className={`w-4 h-4 ${isActive ? "text-brand-500" : "text-gray-400"}`} />
              <span className="flex-1 text-left truncate">{item.label}</span>
              {item.badge && (
                <span className="text-[9px] px-1.5 py-0.5 rounded bg-surface-700/80 text-gray-300 font-semibold uppercase">
                  {item.badge}
                </span>
              )}
              {item.isApproval && pendingApprovalsCount > 0 && (
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-400 font-bold border border-amber-500/30">
                  {pendingApprovalsCount}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {/* Footer System Status Badge */}
      <div className="p-3 border-t border-surface-800 bg-surface-900/50">
        <div className="flex items-center gap-2 text-[11px] text-gray-400">
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
          <span>Creator Brain Core: Active</span>
        </div>
      </div>
    </aside>
  );
}
