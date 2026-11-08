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
  Sparkles,
  MessageSquare,
  Edit3,
  Check,
  X,
  Tag,
  BarChart3,
  ChevronDown,
  ChevronUp,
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

interface TranscriptWord {
  id: string;
  word: string;
  start_time: number;
  end_time: number;
  confidence: number;
}

interface TranscriptSegment {
  id: string;
  segment_index: number;
  start_time: number;
  end_time: number;
  text: string;
  language: string;
  confidence: number;
  speaker_id: string | null;
  words: TranscriptWord[];
}

interface TranscriptData {
  id: string;
  source_media_id: string;
  project_id: string;
  language: string;
  detected_language: string;
  duration_seconds: number;
  full_text: string;
  status: string;
  provider_name: string;
  segments: TranscriptSegment[];
  created_at: string;
}

interface HighlightCandidate {
  id: string;
  source_media_id: string;
  project_id: string;
  title: string;
  start_time: number;
  end_time: number;
  duration_seconds: number;
  category: "HOOK" | "STORY" | "INSIGHT" | "PUNCHLINE" | string;
  overall_score: number;
  hook_score: number;
  retention_score: number;
  flow_score: number;
  explanation: string;
  transcript_excerpt: string;
  status: "CANDIDATE" | "ACCEPTED" | "REJECTED" | "EDITED" | string;
  metadata_json: Record<string, any>;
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

  // Tab & Stage 3 States
  const [activeTab, setActiveTab] = useState<"highlights" | "transcript" | "metadata">("highlights");
  
  // Transcript States
  const [transcript, setTranscript] = useState<TranscriptData | null>(null);
  const [loadingTranscript, setLoadingTranscript] = useState<boolean>(false);
  const [transcribing, setTranscribing] = useState<boolean>(false);
  const [transcriptError, setTranscriptError] = useState<string | null>(null);
  const [editingSegmentId, setEditingSegmentId] = useState<string | null>(null);
  const [editingSegmentText, setEditingSegmentText] = useState<string>("");
  const [savingSegment, setSavingSegment] = useState<boolean>(false);
  const [expandedSegmentId, setExpandedSegmentId] = useState<string | null>(null);

  // Highlights States
  const [highlights, setHighlights] = useState<HighlightCandidate[]>([]);
  const [loadingHighlights, setLoadingHighlights] = useState<boolean>(false);
  const [generatingHighlights, setGeneratingHighlights] = useState<boolean>(false);
  const [highlightError, setHighlightError] = useState<string | null>(null);
  const [updatingCandidateId, setUpdatingCandidateId] = useState<string | null>(null);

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

  useEffect(() => {
    if (selectedMedia) {
      fetchTranscript(selectedMedia.id);
      fetchHighlights(selectedMedia.id);
    } else {
      setTranscript(null);
      setHighlights([]);
    }
  }, [selectedMedia?.id]);

  const fetchTranscript = async (mediaId: string) => {
    setLoadingTranscript(true);
    setTranscriptError(null);
    try {
      const res = await fetch(`/api/v1/transcripts/${mediaId}`, {
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (res.ok) {
        const data = await res.json();
        setTranscript(data);
      } else if (res.status === 404) {
        setTranscript(null);
      } else {
        const err = await res.json();
        setTranscriptError(err.detail || "Failed to load transcript");
      }
    } catch (e: any) {
      setTranscriptError(e.message || "Network error loading transcript");
    } finally {
      setLoadingTranscript(false);
    }
  };

  const handleTranscribe = async () => {
    if (!selectedMedia) return;
    setTranscribing(true);
    setTranscriptError(null);
    try {
      const res = await fetch(`/api/v1/transcripts/transcribe/${selectedMedia.id}`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass",
        },
        body: JSON.stringify({}),
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Transcription failed");
      }
      const data = await res.json();
      setTranscript(data);
      setActiveTab("transcript");
    } catch (e: any) {
      setTranscriptError(e.message || "Failed to transcribe audio");
    } finally {
      setTranscribing(false);
    }
  };

  const handleSaveSegment = async (segmentId: string) => {
    setSavingSegment(true);
    try {
      const res = await fetch(`/api/v1/transcripts/segments/${segmentId}`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass",
        },
        body: JSON.stringify({ text: editingSegmentText }),
      });
      if (res.ok) {
        const updatedSeg = await res.json();
        if (transcript) {
          setTranscript({
            ...transcript,
            segments: transcript.segments.map((s) => (s.id === segmentId ? updatedSeg : s)),
          });
        }
        setEditingSegmentId(null);
      }
    } catch (e) {
      console.error("Failed to update transcript segment:", e);
    } finally {
      setSavingSegment(false);
    }
  };

  const fetchHighlights = async (mediaId: string) => {
    setLoadingHighlights(true);
    setHighlightError(null);
    try {
      const res = await fetch(`/api/v1/highlights/${mediaId}`, {
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (res.ok) {
        const data = await res.json();
        setHighlights(data);
      }
    } catch (e: any) {
      setHighlightError(e.message || "Failed to fetch highlights");
    } finally {
      setLoadingHighlights(false);
    }
  };

  const handleGenerateHighlights = async () => {
    if (!selectedMedia) return;
    setGeneratingHighlights(true);
    setHighlightError(null);
    try {
      const res = await fetch(`/api/v1/highlights/generate/${selectedMedia.id}`, {
        method: "POST",
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Highlight scoring failed");
      }
      const data = await res.json();
      setHighlights(data);
      setActiveTab("highlights");
    } catch (e: any) {
      setHighlightError(e.message || "Failed to generate highlight candidates");
    } finally {
      setGeneratingHighlights(false);
    }
  };

  const handleUpdateCandidate = async (
    candidateId: string,
    newStatus?: string,
    newStart?: number,
    newEnd?: number
  ) => {
    setUpdatingCandidateId(candidateId);
    try {
      const payload: any = {};
      if (newStatus) payload.status = newStatus;
      if (newStart !== undefined) payload.start_time = newStart;
      if (newEnd !== undefined) payload.end_time = newEnd;

      const res = await fetch(`/api/v1/highlights/${candidateId}`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass",
        },
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        const updated = await res.json();
        setHighlights((prev) => prev.map((h) => (h.id === candidateId ? updated : h)));
      }
    } catch (e) {
      console.error("Failed to update candidate:", e);
    } finally {
      setUpdatingCandidateId(null);
    }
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

              {/* Studio Action Bar */}
              <div className="flex flex-wrap items-center justify-between gap-3 p-4 bg-surface-900 rounded-lg border border-surface-800">
                <div className="flex items-center gap-2">
                  <button
                    onClick={handleTranscribe}
                    disabled={transcribing}
                    className="px-3.5 py-2 bg-brand-500 hover:bg-brand-600 disabled:opacity-50 text-white font-medium text-xs rounded-lg transition-colors flex items-center gap-2"
                  >
                    <MessageSquare className="w-3.5 h-3.5" />
                    {transcribing ? "Transcribing Audio..." : transcript ? "Re-transcribe Audio" : "Transcribe Dialogue"}
                  </button>

                  <button
                    onClick={handleGenerateHighlights}
                    disabled={generatingHighlights || !transcript}
                    className="px-3.5 py-2 bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-white font-medium text-xs rounded-lg transition-colors flex items-center gap-2"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    {generatingHighlights ? "Scoring Highlights..." : "Analyze & Score Highlights"}
                  </button>
                </div>

                <div className="flex items-center gap-1 bg-surface-800 p-1 rounded-lg border border-surface-700">
                  <button
                    onClick={() => setActiveTab("highlights")}
                    className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors flex items-center gap-1.5 ${
                      activeTab === "highlights"
                        ? "bg-brand-500 text-white"
                        : "text-surface-400 hover:text-white"
                    }`}
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    Highlights ({highlights.length})
                  </button>
                  <button
                    onClick={() => setActiveTab("transcript")}
                    className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors flex items-center gap-1.5 ${
                      activeTab === "transcript"
                        ? "bg-brand-500 text-white"
                        : "text-surface-400 hover:text-white"
                    }`}
                  >
                    <MessageSquare className="w-3.5 h-3.5" />
                    Transcript {transcript ? `(${transcript.segments.length})` : ""}
                  </button>
                  <button
                    onClick={() => setActiveTab("metadata")}
                    className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors flex items-center gap-1.5 ${
                      activeTab === "metadata"
                        ? "bg-brand-500 text-white"
                        : "text-surface-400 hover:text-white"
                    }`}
                  >
                    <Info className="w-3.5 h-3.5" />
                    FFprobe
                  </button>
                </div>
              </div>

              {/* Error messages */}
              {transcriptError && (
                <div className="p-3 bg-red-500/10 border border-red-500/20 text-red-400 rounded-lg text-xs flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0" />
                  <span>{transcriptError}</span>
                </div>
              )}
              {highlightError && (
                <div className="p-3 bg-red-500/10 border border-red-500/20 text-red-400 rounded-lg text-xs flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0" />
                  <span>{highlightError}</span>
                </div>
              )}

              {/* Tab 1: AI Highlight Candidates */}
              {activeTab === "highlights" && (
                <div className="space-y-4">
                  <div className="p-3 bg-blue-500/10 border border-blue-500/20 rounded-lg text-[11px] text-blue-300 flex items-start gap-2">
                    <Info className="w-4 h-4 shrink-0 text-blue-400 mt-0.5" />
                    <div>
                      <span className="font-semibold text-blue-200">Heuristic Quality Metrics: </span>
                      Scores represent speech density, linguistic hook cues, and scene completeness. Creator OS never fabricates algorithmic reach or guaranteed view counts.
                    </div>
                  </div>

                  {loadingHighlights ? (
                    <div className="p-8 text-center text-xs text-surface-400">Loading highlight candidates...</div>
                  ) : highlights.length === 0 ? (
                    <div className="p-8 bg-surface-900 rounded-xl border border-surface-800 text-center space-y-3">
                      <Sparkles className="w-8 h-8 text-surface-600 mx-auto" />
                      <p className="text-xs text-surface-400">
                        {transcript
                          ? "No highlight candidates generated yet. Click 'Analyze & Score Highlights' to scan scene boundaries and acoustic cues."
                          : "Transcribe the media first to generate highlight candidate clips."}
                      </p>
                      {transcript && (
                        <button
                          onClick={handleGenerateHighlights}
                          disabled={generatingHighlights}
                          className="px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white font-medium text-xs rounded-lg transition-colors inline-flex items-center gap-2"
                        >
                          <Sparkles className="w-3.5 h-3.5" />
                          Score Highlights Now
                        </button>
                      )}
                    </div>
                  ) : (
                    <div className="space-y-3">
                      {highlights.map((cand, idx) => (
                        <div
                          key={cand.id}
                          className="bg-surface-900 p-4 rounded-xl border border-surface-800 space-y-3"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-surface-800 pb-3">
                            <div className="flex items-center gap-2">
                              <span className="w-6 h-6 rounded-full bg-brand-500/20 text-brand-400 font-bold text-xs flex items-center justify-center">
                                #{idx + 1}
                              </span>
                              <h5 className="text-sm font-bold text-white">{cand.title}</h5>
                              <span
                                className={`text-[10px] font-semibold uppercase px-2 py-0.5 rounded-full ${
                                  cand.category === "HOOK"
                                    ? "bg-amber-500/10 text-amber-400 border border-amber-500/20"
                                    : cand.category === "PUNCHLINE"
                                    ? "bg-red-500/10 text-red-400 border border-red-500/20"
                                    : cand.category === "INSIGHT"
                                    ? "bg-cyan-500/10 text-cyan-400 border border-cyan-500/20"
                                    : "bg-purple-500/10 text-purple-400 border border-purple-500/20"
                                }`}
                              >
                                {cand.category}
                              </span>
                            </div>

                            <div className="flex items-center gap-2">
                              <span className="text-xs text-surface-400 font-mono">
                                Score:{" "}
                                <strong className="text-brand-400 font-bold text-sm">
                                  {cand.overall_score}
                                </strong>
                                /100
                              </span>
                              <span
                                className={`text-[10px] px-2 py-0.5 rounded-full uppercase font-medium ${
                                  cand.status === "ACCEPTED"
                                    ? "bg-emerald-500/20 text-emerald-400"
                                    : cand.status === "REJECTED"
                                    ? "bg-red-500/20 text-red-400"
                                    : "bg-surface-800 text-surface-300"
                                }`}
                              >
                                {cand.status}
                              </span>
                            </div>
                          </div>

                          <div className="grid grid-cols-3 gap-2">
                            <div className="bg-surface-850 p-2 rounded-lg border border-surface-800 text-center">
                              <span className="text-[10px] text-surface-400 block">Hook Impact</span>
                              <span className="text-xs font-bold text-amber-400">{cand.hook_score}/100</span>
                            </div>
                            <div className="bg-surface-850 p-2 rounded-lg border border-surface-800 text-center">
                              <span className="text-[10px] text-surface-400 block">Retention Density</span>
                              <span className="text-xs font-bold text-emerald-400">{cand.retention_score}/100</span>
                            </div>
                            <div className="bg-surface-850 p-2 rounded-lg border border-surface-800 text-center">
                              <span className="text-[10px] text-surface-400 block">Flow & Scene</span>
                              <span className="text-xs font-bold text-blue-400">{cand.flow_score}/100</span>
                            </div>
                          </div>

                          <div className="text-xs text-surface-300 bg-surface-850 p-2.5 rounded-lg border border-surface-800">
                            <p className="font-medium text-surface-400 text-[10px] uppercase mb-1">
                              Selection Explanation:
                            </p>
                            <p>{cand.explanation}</p>
                          </div>

                          <div className="text-xs text-surface-300 bg-surface-800/50 p-2.5 rounded-lg border border-surface-800 italic">
                            &ldquo;{cand.transcript_excerpt}&rdquo;
                          </div>

                          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
                            <div className="flex items-center gap-2 text-xs text-surface-400 font-mono">
                              <Clock className="w-3.5 h-3.5 text-brand-400" />
                              <span>{cand.start_time.toFixed(1)}s</span>
                              <span>→</span>
                              <span>{cand.end_time.toFixed(1)}s</span>
                              <span className="text-surface-500">({cand.duration_seconds.toFixed(1)}s duration)</span>
                            </div>

                            <div className="flex items-center gap-2">
                              {cand.status !== "ACCEPTED" && (
                                <button
                                  onClick={() => handleUpdateCandidate(cand.id, "ACCEPTED")}
                                  disabled={updatingCandidateId === cand.id}
                                  className="px-2.5 py-1 bg-emerald-600 hover:bg-emerald-700 text-white text-xs rounded-md transition-colors flex items-center gap-1 font-medium"
                                >
                                  <Check className="w-3.5 h-3.5" />
                                  Accept for Shorts
                                </button>
                              )}
                              {cand.status !== "REJECTED" && (
                                <button
                                  onClick={() => handleUpdateCandidate(cand.id, "REJECTED")}
                                  disabled={updatingCandidateId === cand.id}
                                  className="px-2.5 py-1 bg-surface-800 hover:bg-surface-700 text-red-400 text-xs rounded-md transition-colors flex items-center gap-1 font-medium"
                                >
                                  <X className="w-3.5 h-3.5" />
                                  Reject
                                </button>
                              )}
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Tab 2: Interactive Transcript */}
              {activeTab === "transcript" && (
                <div className="space-y-4">
                  {loadingTranscript ? (
                    <div className="p-8 text-center text-xs text-surface-400">Loading transcript...</div>
                  ) : !transcript ? (
                    <div className="p-8 bg-surface-900 rounded-xl border border-surface-800 text-center space-y-3">
                      <MessageSquare className="w-8 h-8 text-surface-600 mx-auto" />
                      <p className="text-xs text-surface-400">
                        No transcript generated for this media yet. Click &lsquo;Transcribe Dialogue&rsquo; to begin.
                      </p>
                      <button
                        onClick={handleTranscribe}
                        disabled={transcribing}
                        className="px-4 py-2 bg-brand-500 hover:bg-brand-600 text-white font-medium text-xs rounded-lg transition-colors inline-flex items-center gap-2"
                      >
                        <MessageSquare className="w-3.5 h-3.5" />
                        Transcribe Now
                      </button>
                    </div>
                  ) : (
                    <div className="space-y-3">
                      <div className="flex items-center justify-between p-3 bg-surface-900 rounded-lg border border-surface-800 text-xs text-surface-300">
                        <div>
                          <span className="font-semibold text-white">Language: </span>
                          <span className="uppercase text-brand-400 font-mono">{transcript.language}</span>
                          <span className="text-surface-500 mx-2">•</span>
                          <span className="font-semibold text-white">Provider: </span>
                          <span className="text-surface-400">{transcript.provider_name}</span>
                        </div>
                        <span className="text-surface-400">{transcript.segments.length} segments</span>
                      </div>

                      <div className="space-y-2 max-h-[460px] overflow-y-auto pr-1">
                        {transcript.segments.map((seg) => (
                          <div
                            key={seg.id}
                            className="bg-surface-900 p-3 rounded-lg border border-surface-800 text-xs space-y-2"
                          >
                            <div className="flex items-center justify-between text-[11px] text-surface-400 font-mono">
                              <span>
                                [{seg.start_time.toFixed(1)}s - {seg.end_time.toFixed(1)}s]
                              </span>
                              <div className="flex items-center gap-2">
                                {seg.speaker_id && (
                                  <span className="px-1.5 py-0.5 rounded bg-surface-800 text-surface-300 text-[10px]">
                                    {seg.speaker_id}
                                  </span>
                                )}
                                <button
                                  onClick={() => {
                                    if (expandedSegmentId === seg.id) {
                                      setExpandedSegmentId(null);
                                    } else {
                                      setExpandedSegmentId(seg.id);
                                    }
                                  }}
                                  className="text-surface-400 hover:text-white"
                                  title="Inspect word timestamps"
                                >
                                  {expandedSegmentId === seg.id ? (
                                    <ChevronUp className="w-3.5 h-3.5" />
                                  ) : (
                                    <ChevronDown className="w-3.5 h-3.5" />
                                  )}
                                </button>
                                <button
                                  onClick={() => {
                                    setEditingSegmentId(seg.id);
                                    setEditingSegmentText(seg.text);
                                  }}
                                  className="text-brand-400 hover:text-brand-300"
                                  title="Edit segment text"
                                >
                                  <Edit3 className="w-3.5 h-3.5" />
                                </button>
                              </div>
                            </div>

                            {editingSegmentId === seg.id ? (
                              <div className="space-y-2">
                                <textarea
                                  value={editingSegmentText}
                                  onChange={(e) => setEditingSegmentText(e.target.value)}
                                  className="w-full bg-surface-950 border border-brand-500 text-white rounded-lg p-2 text-xs outline-none"
                                  rows={2}
                                />
                                <div className="flex items-center gap-2 justify-end">
                                  <button
                                    onClick={() => setEditingSegmentId(null)}
                                    className="px-2 py-1 text-xs text-surface-400 hover:text-white"
                                  >
                                    Cancel
                                  </button>
                                  <button
                                    onClick={() => handleSaveSegment(seg.id)}
                                    disabled={savingSegment}
                                    className="px-3 py-1 bg-brand-500 hover:bg-brand-600 text-white text-xs rounded-md"
                                  >
                                    Save
                                  </button>
                                </div>
                              </div>
                            ) : (
                              <p className="text-surface-200 leading-relaxed">{seg.text}</p>
                            )}

                            {/* Word timestamps accordion */}
                            {expandedSegmentId === seg.id && seg.words && seg.words.length > 0 && (
                              <div className="pt-2 border-t border-surface-800 flex flex-wrap gap-1.5">
                                {seg.words.map((w) => (
                                  <span
                                    key={w.id}
                                    className="px-1.5 py-0.5 rounded bg-surface-800 text-[10px] text-surface-300 font-mono"
                                    title={`Confidence: ${(w.confidence * 100).toFixed(0)}%`}
                                  >
                                    {w.word}{" "}
                                    <span className="text-surface-500 text-[9px]">
                                      {w.start_time.toFixed(1)}s
                                    </span>
                                  </span>
                                ))}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Tab 3: FFprobe Technical Parameters */}
              {activeTab === "metadata" && (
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
              )}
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
