"use client";

import React, { useState, useEffect, useRef } from "react";
import {
  UploadCloud,
  Film,
  CheckCircle2,
  AlertCircle,
  Play,
  RotateCcw,
  Scissors,
  FileVideo,
  Clock,
  Layers,
  HardDrive,
  Info,
} from "lucide-react";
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
  frame_rate: number;
  video_codec: string | null;
  audio_codec: string | null;
  audio_channels: number;
  audio_sample_rate: number;
  overall_bitrate: number | null;
  rotation: number;
  status: string;
  created_at: string;
}

interface LongToShortsViewProps {
  projects: Project[];
  activeProjectId?: string;
  onSelectProject?: (id: string) => void;
}

export default function LongToShortsView({
  projects,
  activeProjectId,
  onSelectProject,
}: LongToShortsViewProps) {
  const [selectedProjectId, setSelectedProjectId] = useState<string>(
    activeProjectId || (projects.length > 0 ? projects[0].id : "")
  );
  const [projectMedia, setProjectMedia] = useState<SourceMedia[]>([]);
  const [loadingMedia, setLoadingMedia] = useState<boolean>(false);
  const [selectedMedia, setSelectedMedia] = useState<SourceMedia | null>(null);

  // Upload States
  const [fileToUpload, setFileToUpload] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [uploadStatusMsg, setUploadStatusMsg] = useState<string>("");
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (selectedProjectId) {
      fetchProjectMedia(selectedProjectId);
    }
  }, [selectedProjectId]);

  const fetchProjectMedia = async (projId: string) => {
    setLoadingMedia(true);
    try {
      const res = await fetch(`/api/v1/media/projects/${projId}`, {
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (res.ok) {
        const data = await res.json();
        setProjectMedia(data);
        if (data.length > 0 && !selectedMedia) {
          setSelectedMedia(data[0]);
        }
      }
    } catch (err) {
      console.warn("Failed to load project media:", err);
    } finally {
      setLoadingMedia(false);
    }
  };

  const handleStartUpload = async () => {
    if (!fileToUpload || !selectedProjectId) return;
    setIsUploading(true);
    setUploadProgress(0);
    setUploadError(null);
    abortControllerRef.current = new AbortController();

    try {
      // Memory-efficient upload: 5MB chunks without buffering entire multi-GB file in browser memory
      const chunkSize = 5 * 1024 * 1024; // 5MB chunks
      const totalChunks = Math.ceil(fileToUpload.size / chunkSize);

      setUploadStatusMsg("Initializing resumable chunked upload on server...");
      const initRes = await fetch("/api/v1/media/upload/init", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass",
        },
        body: JSON.stringify({
          project_id: selectedProjectId,
          file_name: fileToUpload.name,
          file_size_bytes: fileToUpload.size,
          chunk_size_bytes: chunkSize,
          expected_sha256: "AUTHORITATIVE_SERVER",
          mime_type: fileToUpload.type || "video/mp4",
        }),
      });

      if (!initRes.ok) {
        const err = await initRes.json();
        throw new Error(err.detail || "Failed to initialize upload session");
      }

      const initData = await initRes.json();
      const sessionId = initData.session_id;
      setActiveSessionId(sessionId);

      // Check upload status in case of resumed transfer
      const statusRes = await fetch(`/api/v1/media/upload/status/${sessionId}`, {
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      const statusData = statusRes.ok ? await statusRes.json() : null;
      const missingSet = new Set<number>(statusData ? statusData.missing_chunks : Array.from({ length: totalChunks }, (_, i) => i));

      // Upload missing chunks sequentially
      for (let chunkIdx = 0; chunkIdx < totalChunks; chunkIdx++) {
        if (abortControllerRef.current?.signal.aborted) {
          throw new Error("Upload aborted by user");
        }

        if (!missingSet.has(chunkIdx)) {
          // Already uploaded
          continue;
        }

        const start = chunkIdx * chunkSize;
        const end = Math.min(fileToUpload.size, (chunkIdx + 1) * chunkSize);
        const chunkBlob = fileToUpload.slice(start, end);
        const chunkBuffer = await chunkBlob.arrayBuffer();

        // Compute chunk SHA-256 for only this 5MB slice
        const chunkHashBuf = await crypto.subtle.digest("SHA-256", chunkBuffer);
        const chunkSha = Array.from(new Uint8Array(chunkHashBuf))
          .map((b) => b.toString(16).padStart(2, "0"))
          .join("");

        setUploadStatusMsg(
          `Uploading chunk ${chunkIdx + 1}/${totalChunks} (${(
            chunkBlob.size / 1024 / 1024
          ).toFixed(1)} MB)...`
        );

        const formData = new FormData();
        formData.append("session_id", sessionId);
        formData.append("chunk_index", chunkIdx.toString());
        formData.append("offset_bytes", start.toString());
        formData.append("chunk_sha256", chunkSha);
        formData.append("chunk_file", chunkBlob, `chunk_${chunkIdx}.part`);

        const chunkRes = await fetch("/api/v1/media/upload/chunk", {
          method: "POST",
          headers: { "X-Session-Token": "dev_session_token_bypass" },
          body: formData,
          signal: abortControllerRef.current?.signal,
        });

        if (!chunkRes.ok) {
          const err = await chunkRes.json();
          throw new Error(err.detail || `Error uploading chunk ${chunkIdx}`);
        }

        const pct = Math.round(((chunkIdx + 1) / totalChunks) * 100);
        setUploadProgress(pct);
      }

      // Step 4: Complete session & trigger FFprobe extraction
      setUploadStatusMsg("Verifying file checksum & extracting FFprobe metadata...");
      const compRes = await fetch(`/api/v1/media/upload/complete/${sessionId}`, {
        method: "POST",
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });

      if (!compRes.ok) {
        const err = await compRes.json();
        throw new Error(err.detail || "Error finalizing media assembly");
      }

      const mediaRecord: SourceMedia = await compRes.json();
      setUploadStatusMsg("Upload and metadata extraction complete!");
      setFileToUpload(null);
      setSelectedMedia(mediaRecord);
      fetchProjectMedia(selectedProjectId);
    } catch (err: any) {
      setUploadError(err.message || "Upload failed");
    } finally {
      setIsUploading(false);
      setActiveSessionId(null);
    }
  };

  const handleCancelUpload = async () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    if (activeSessionId) {
      try {
        await fetch(`/api/v1/media/upload/cancel/${activeSessionId}`, {
          method: "POST",
          headers: { "X-Session-Token": "dev_session_token_bypass" },
        });
      } catch (e) {
        // Ignored
      }
    }
    setIsUploading(false);
    setUploadStatusMsg("Upload cancelled.");
  };

  return (
    <div className="space-y-6">
      {/* Top Header & Project Selection */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-surface-850 p-6 rounded-xl border border-surface-800">
        <div>
          <div className="flex items-center gap-2">
            <Scissors className="w-5 h-5 text-brand-500" />
            <h2 className="text-xl font-bold text-white">Long-to-Shorts Studio</h2>
          </div>
          <p className="text-xs text-surface-400 mt-1">
            Ingest long-form YouTube or raw podcasts, extract HarfBuzz captions, and repurpose into 9:16 Shorts & Reels.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <label className="text-xs text-surface-400 font-medium">Active Project:</label>
          <select
            value={selectedProjectId}
            onChange={(e) => {
              setSelectedProjectId(e.target.value);
              if (onSelectProject) onSelectProject(e.target.value);
            }}
            className="bg-surface-800 border border-surface-700 text-white text-xs rounded-lg px-3 py-2 outline-none focus:border-brand-500"
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.language})
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Upload & Ingest Panel */}
        <div className="lg:col-span-1 space-y-6">
          <div className="bg-surface-850 p-6 rounded-xl border border-surface-800 space-y-4">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <UploadCloud className="w-4 h-4 text-brand-400" />
              Resumable Media Ingestion
            </h3>

            {/* Drag & Drop Zone */}
            <div
              className={`border-2 border-dashed rounded-xl p-6 text-center transition-colors ${
                fileToUpload
                  ? "border-brand-500 bg-brand-500/5"
                  : "border-surface-700 hover:border-surface-600 bg-surface-900/50"
              }`}
            >
              <input
                type="file"
                id="videoFileInput"
                accept="video/mp4,video/quicktime,video/x-matroska,video/webm"
                className="hidden"
                disabled={isUploading}
                onChange={(e) => {
                  if (e.target.files && e.target.files[0]) {
                    setFileToUpload(e.target.files[0]);
                    setUploadError(null);
                  }
                }}
              />
              <label htmlFor="videoFileInput" className="cursor-pointer block">
                <FileVideo className="w-10 h-10 text-surface-400 mx-auto mb-2" />
                {fileToUpload ? (
                  <div>
                    <p className="text-xs font-semibold text-brand-400 truncate max-w-[200px] mx-auto">
                      {fileToUpload.name}
                    </p>
                    <p className="text-[10px] text-surface-500 mt-0.5">
                      {(fileToUpload.size / (1024 * 1024)).toFixed(2)} MB • Click to replace
                    </p>
                  </div>
                ) : (
                  <div>
                    <p className="text-xs font-medium text-surface-300">
                      Click or drag MP4, MOV, MKV to upload
                    </p>
                    <p className="text-[10px] text-surface-500 mt-1">
                      Resumable 5MB chunking • SHA-256 verified
                    </p>
                  </div>
                )}
              </label>
            </div>

            {/* Upload Progress & Controls */}
            {isUploading && (
              <div className="space-y-2 bg-surface-900 p-3 rounded-lg border border-surface-800">
                <div className="flex justify-between text-xs">
                  <span className="text-surface-300 truncate max-w-[180px]">{uploadStatusMsg}</span>
                  <span className="text-brand-400 font-bold">{uploadProgress}%</span>
                </div>
                <div className="w-full bg-surface-800 rounded-full h-1.5 overflow-hidden">
                  <div
                    className="bg-brand-500 h-1.5 rounded-full transition-all duration-300"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
                <button
                  onClick={handleCancelUpload}
                  className="w-full text-center text-[11px] text-red-400 hover:text-red-300 mt-1"
                >
                  Cancel Upload
                </button>
              </div>
            )}

            {uploadError && (
              <div className="flex items-center gap-2 p-3 bg-red-500/10 border border-red-500/20 text-red-400 rounded-lg text-xs">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{uploadError}</span>
              </div>
            )}

            {!isUploading && fileToUpload && (
              <button
                onClick={handleStartUpload}
                className="w-full py-2.5 px-4 bg-brand-500 hover:bg-brand-600 text-white font-medium text-xs rounded-lg transition-colors flex items-center justify-center gap-2"
              >
                <UploadCloud className="w-4 h-4" />
                Upload & Extract Metadata
              </button>
            )}

            {/* Ingested Media List */}
            <div className="pt-4 border-t border-surface-800">
              <h4 className="text-xs font-semibold text-surface-400 uppercase tracking-wider mb-2">
                Project Media ({projectMedia.length})
              </h4>
              {loadingMedia ? (
                <p className="text-xs text-surface-500">Loading ingested files...</p>
              ) : projectMedia.length === 0 ? (
                <p className="text-xs text-surface-500">No media uploaded for this project yet.</p>
              ) : (
                <div className="space-y-2 max-h-56 overflow-y-auto">
                  {projectMedia.map((m) => (
                    <div
                      key={m.id}
                      onClick={() => setSelectedMedia(m)}
                      className={`p-2.5 rounded-lg border text-left cursor-pointer transition-colors ${
                        selectedMedia?.id === m.id
                          ? "bg-brand-500/10 border-brand-500/40 text-white"
                          : "bg-surface-900 border-surface-800 hover:border-surface-700 text-surface-300"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <p className="text-xs font-medium truncate max-w-[170px]">{m.file_name}</p>
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-surface-800 text-brand-400 font-mono">
                          {m.aspect_ratio}
                        </span>
                      </div>
                      <div className="flex items-center gap-2 text-[10px] text-surface-400 mt-1">
                        <span>{m.duration_seconds.toFixed(1)}s</span>
                        <span>•</span>
                        <span>{(m.file_size_bytes / (1024 * 1024)).toFixed(1)} MB</span>
                        <span>•</span>
                        <span>{m.frame_rate} fps</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Right 2 Columns: Video Preview Player & FFprobe Technical Inspector */}
        <div className="lg:col-span-2 space-y-6">
          {selectedMedia ? (
            <div className="bg-surface-850 p-6 rounded-xl border border-surface-800 space-y-6">
              <div className="flex items-center justify-between border-b border-surface-800 pb-4">
                <div>
                  <h3 className="text-base font-bold text-white">{selectedMedia.file_name}</h3>
                  <p className="text-xs text-surface-400 font-mono mt-0.5">
                    SHA-256: {selectedMedia.sha256_hash.substring(0, 16)}...
                  </p>
                </div>
                <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                  {selectedMedia.status}
                </span>
              </div>

              {/* Video Player Streaming with Range Header scrubbing */}
              <div className="bg-black rounded-lg overflow-hidden max-h-[420px] flex items-center justify-center border border-surface-800">
                <video
                  key={selectedMedia.id}
                  controls
                  className="max-h-[420px] w-auto mx-auto"
                  preload="metadata"
                >
                  <source
                    src={`/api/v1/media/${selectedMedia.id}/stream?token=dev_session_token_bypass`}
                    type={selectedMedia.mime_type}
                  />
                  Your browser does not support video streaming.
                </video>
              </div>

              {/* FFprobe Extracted Metadata Cards */}
              <div>
                <h4 className="text-xs font-semibold text-surface-400 uppercase tracking-wider mb-3">
                  FFprobe Technical Parameters
                </h4>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="bg-surface-900 p-3 rounded-lg border border-surface-800">
                    <span className="text-[10px] text-surface-400 block">Resolution</span>
                    <span className="text-sm font-bold text-white">
                      {selectedMedia.width} x {selectedMedia.height}
                    </span>
                    <span className="text-[10px] text-brand-400 block mt-0.5">
                      {selectedMedia.aspect_ratio}
                    </span>
                  </div>

                  <div className="bg-surface-900 p-3 rounded-lg border border-surface-800">
                    <span className="text-[10px] text-surface-400 block">Duration & FPS</span>
                    <span className="text-sm font-bold text-white">
                      {selectedMedia.duration_seconds.toFixed(1)}s
                    </span>
                    <span className="text-[10px] text-surface-400 block mt-0.5">
                      {selectedMedia.frame_rate} fps
                    </span>
                  </div>

                  <div className="bg-surface-900 p-3 rounded-lg border border-surface-800">
                    <span className="text-[10px] text-surface-400 block">Video Codec</span>
                    <span className="text-sm font-bold text-white uppercase">
                      {selectedMedia.video_codec || "N/A"}
                    </span>
                    <span className="text-[10px] text-surface-400 block mt-0.5">
                      Rotation: {selectedMedia.rotation}°
                    </span>
                  </div>

                  <div className="bg-surface-900 p-3 rounded-lg border border-surface-800">
                    <span className="text-[10px] text-surface-400 block">Audio Stream</span>
                    <span className="text-sm font-bold text-white uppercase">
                      {selectedMedia.audio_codec || "N/A"}
                    </span>
                    <span className="text-[10px] text-surface-400 block mt-0.5">
                      {selectedMedia.audio_channels}ch • {selectedMedia.audio_sample_rate} Hz
                    </span>
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <div className="bg-surface-850 p-12 rounded-xl border border-surface-800 text-center flex flex-col items-center justify-center min-h-[350px]">
              <Film className="w-12 h-12 text-surface-600 mb-3" />
              <h3 className="text-sm font-bold text-white">No Media Selected</h3>
              <p className="text-xs text-surface-400 max-w-sm mt-1">
                Select an ingested media file on the left or upload a long-form video to inspect FFprobe technical metadata and prepare clips.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
