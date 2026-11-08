"use client";

import React, { useState, useEffect } from "react";
import { Folder, Film, Music, FileText, CheckCircle2, Search, ExternalLink, HardDrive } from "lucide-react";
import type { Project } from "@creator-os/shared-types";

interface SourceMedia {
  id: string;
  project_id: string;
  file_name: string;
  file_size_bytes: number;
  storage_path: string;
  sha256_hash: string;
  mime_type: string;
  duration_seconds: number;
  width: number;
  height: number;
  aspect_ratio: string;
  status: string;
  created_at: string;
}

interface AssetLibraryViewProps {
  projects: Project[];
}

export default function AssetLibraryView({ projects }: AssetLibraryViewProps) {
  const [selectedProjectId, setSelectedProjectId] = useState<string>("ALL");
  const [assets, setAssets] = useState<SourceMedia[]>([]);
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);

  useEffect(() => {
    fetchAllAssets();
  }, [projects]);

  const fetchAllAssets = async () => {
    setLoading(true);
    try {
      const all: SourceMedia[] = [];
      for (const p of projects) {
        const res = await fetch(`/api/v1/media/projects/${p.id}`, {
          headers: { "X-Session-Token": "dev_session_token_bypass" },
        });
        if (res.ok) {
          const data: SourceMedia[] = await res.json();
          all.push(...data);
        }
      }
      setAssets(all);
    } catch (e) {
      console.warn("Error fetching assets:", e);
    } finally {
      setLoading(false);
    }
  };

  const filteredAssets = assets.filter((a) => {
    const matchesProj = selectedProjectId === "ALL" || a.project_id === selectedProjectId;
    const matchesQuery = a.file_name.toLowerCase().includes(searchQuery.toLowerCase());
    return matchesProj && matchesQuery;
  });

  return (
    <div className="space-y-6">
      <div className="bg-surface-850 p-6 rounded-xl border border-surface-800 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <HardDrive className="w-5 h-5 text-brand-500" />
            <h2 className="text-xl font-bold text-white">Asset & Media Library</h2>
          </div>
          <p className="text-xs text-surface-400 mt-1">
            Browse ingested raw footage, extracted audio streams, and rendered video assets across projects.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-surface-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search assets..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="bg-surface-800 border border-surface-700 text-white text-xs rounded-lg pl-9 pr-3 py-2 outline-none focus:border-brand-500 w-48"
            />
          </div>

          <select
            value={selectedProjectId}
            onChange={(e) => setSelectedProjectId(e.target.value)}
            className="bg-surface-800 border border-surface-700 text-white text-xs rounded-lg px-3 py-2 outline-none focus:border-brand-500"
          >
            <option value="ALL">All Projects</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading ? (
        <div className="p-12 text-center text-surface-500 text-xs">Loading media assets...</div>
      ) : filteredAssets.length === 0 ? (
        <div className="bg-surface-850 p-12 rounded-xl border border-surface-800 text-center">
          <Film className="w-10 h-10 text-surface-600 mx-auto mb-3" />
          <h3 className="text-sm font-semibold text-white">No Assets Found</h3>
          <p className="text-xs text-surface-400 mt-1">
            Upload files via the Long-to-Shorts Studio or generate original content to populate your library.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredAssets.map((asset) => (
            <div
              key={asset.id}
              className="bg-surface-850 p-4 rounded-xl border border-surface-800 hover:border-surface-700 transition-colors space-y-3"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Film className="w-4 h-4 text-brand-400 shrink-0" />
                  <span className="text-xs font-semibold text-white truncate max-w-[180px]">
                    {asset.file_name}
                  </span>
                </div>
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 font-medium">
                  {asset.status}
                </span>
              </div>

              <div className="bg-surface-900 p-2.5 rounded-lg space-y-1 text-[11px] text-surface-400 font-mono">
                <div className="flex justify-between">
                  <span>Aspect Ratio:</span>
                  <span className="text-white font-bold">{asset.aspect_ratio}</span>
                </div>
                <div className="flex justify-between">
                  <span>Duration:</span>
                  <span className="text-white">{asset.duration_seconds.toFixed(1)}s</span>
                </div>
                <div className="flex justify-between">
                  <span>Size:</span>
                  <span className="text-white">
                    {(asset.file_size_bytes / (1024 * 1024)).toFixed(2)} MB
                  </span>
                </div>
                <div className="flex justify-between truncate">
                  <span>SHA-256:</span>
                  <span className="text-surface-500">{asset.sha256_hash.substring(0, 12)}...</span>
                </div>
              </div>

              <div className="pt-2 flex justify-end">
                <a
                  href={`/api/v1/media/${asset.id}/stream?token=dev_session_token_bypass`}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs text-brand-400 hover:text-brand-300 flex items-center gap-1"
                >
                  Stream Media <ExternalLink className="w-3 h-3" />
                </a>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
