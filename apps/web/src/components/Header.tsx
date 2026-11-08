"use client";

import React from "react";
import { User, Bell, Radio } from "lucide-react";
import type { SystemHealth } from "@creator-os/shared-types";

interface HeaderProps {
  systemHealth?: SystemHealth | null;
  ownerName?: string;
  onRefreshHealth: () => void;
}

export default function Header({
  systemHealth,
  ownerName = "Owner",
  onRefreshHealth,
}: HeaderProps) {
  const isHealthy = systemHealth?.status === "HEALTHY";
  const isDegraded = systemHealth?.status === "DEGRADED";

  return (
    <header className="h-16 border-b border-surface-800 bg-surface-850 px-6 flex items-center justify-between">
      {/* Live Service Indicator */}
      <div className="flex items-center gap-4">
        <button
          onClick={onRefreshHealth}
          className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-surface-900 border border-surface-700/60 text-xs hover:border-surface-600 transition"
          title="Click to refresh system status"
        >
          <Radio
            className={`w-3.5 h-3.5 ${
              isHealthy
                ? "text-emerald-400 animate-pulse"
                : isDegraded
                ? "text-amber-400"
                : "text-red-400"
            }`}
          />
          <span className="text-gray-300 font-medium">
            {systemHealth ? `System: ${systemHealth.status}` : "Connecting to API..."}
          </span>
        </button>

        <div className="hidden sm:flex items-center gap-2 text-xs text-gray-400">
          <span>Engine:</span>
          <span className="font-mono text-gray-300 text-[11px] bg-surface-800 px-2 py-0.5 rounded">
            FFmpeg 9.0.2 + Temporal 1.10
          </span>
        </div>
      </div>

      {/* Owner Profile & Actions */}
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-2 pl-3 border-l border-surface-700">
          <div className="w-8 h-8 rounded-full bg-surface-700 flex items-center justify-center text-gray-300 border border-surface-600">
            <User className="w-4 h-4" />
          </div>
          <div className="text-xs">
            <p className="font-semibold text-gray-200 leading-none">{ownerName}</p>
            <p className="text-[10px] text-brand-500 font-mono mt-0.5">OWNER ROLE</p>
          </div>
        </div>
      </div>
    </header>
  );
}
