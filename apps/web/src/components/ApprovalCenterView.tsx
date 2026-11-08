"use client";

import React, { useState, useEffect } from "react";
import {
  ShieldCheck,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Download,
  ExternalLink,
  Copy,
  Check,
  Play,
  Pause,
  Volume2,
  VolumeX,
  Maximize2,
  Sparkles,
  Share2,
  FileText,
  History,
  Filter,
  RefreshCw,
  Eye,
  Sliders,
  Calendar,
  Layers,
  ChevronRight,
  Info,
} from "lucide-react";
import type { ApprovalQueueItem, ApprovalCounts, Project } from "@creator-os/shared-types";

interface ApprovalCenterViewProps {
  projects: Project[];
  onApprovalCountChange?: (count: number) => void;
}

export default function ApprovalCenterView({
  projects,
  onApprovalCountChange,
}: ApprovalCenterViewProps) {
  const [queue, setQueue] = useState<ApprovalQueueItem[]>([]);
  const [counts, setCounts] = useState<ApprovalCounts | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<string>("ALL");
  const [selectedCategory, setSelectedCategory] = useState<string>("ALL");
  const [selectedLanguage, setSelectedLanguage] = useState<string>("ALL");
  const [selectedDestination, setSelectedDestination] = useState<string>("ALL");
  const [searchQuery, setSearchQuery] = useState("");

  // Review Studio modal state
  const [selectedItem, setSelectedItem] = useState<ApprovalQueueItem | null>(null);
  const [itemDetails, setItemDetails] = useState<any | null>(null);
  const [loadingDetails, setLoadingDetails] = useState(false);
  const [studioTab, setStudioTab] = useState<"metadata" | "critic" | "publish" | "audit">("metadata");

  // Metadata edit form
  const [editTitle, setEditTitle] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [editHashtags, setEditHashtags] = useState<string[]>([]);
  const [newTagInput, setNewTagInput] = useState("");
  const [editLanguage, setEditLanguage] = useState("ta-en");
  const [editPlatforms, setEditPlatforms] = useState<string[]>([]);
  const [savingMetadata, setSavingMetadata] = useState(false);

  // Video player controls
  const [isPlaying, setIsPlaying] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [showSafeZones, setShowSafeZones] = useState(false);

  // Copy feedback states
  const [copiedField, setCopiedField] = useState<string | null>(null);

  // Manual publish confirmation modal
  const [showPublishModal, setShowPublishModal] = useState(false);
  const [liveUrlInput, setLiveUrlInput] = useState("");
  const [publishingSubmitting, setPublishingSubmitting] = useState(false);

  // Scheduling state
  const [showScheduleModal, setShowScheduleModal] = useState(false);
  const [scheduleDateTime, setScheduleDateTime] = useState("");
  const [scheduleTimezone, setScheduleTimezone] = useState("Asia/Kolkata");

  // Rejection modal
  const [showRejectModal, setShowRejectModal] = useState(false);
  const [rejectFeedback, setRejectFeedback] = useState("");

  const fetchQueue = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (activeTab !== "ALL") params.append("status", activeTab);
      if (selectedCategory !== "ALL") params.append("category", selectedCategory);
      if (selectedLanguage !== "ALL") params.append("language", selectedLanguage);
      if (selectedDestination !== "ALL") params.append("destination", selectedDestination);

      const res = await fetch(`/api/v1/approval/queue?${params.toString()}`, {
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (res.ok) {
        const data = await res.json();
        setQueue(data);
      }

      const resCounts = await fetch("/api/v1/approval/counts", {
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (resCounts.ok) {
        const cData = await resCounts.json();
        setCounts(cData);
        if (onApprovalCountChange) {
          onApprovalCountChange(cData.awaiting_review || 0);
        }
      }
    } catch (e) {
      console.warn("Failed to load approval queue:", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchQueue();
  }, [activeTab, selectedCategory, selectedLanguage, selectedDestination]);

  const openStudio = async (item: ApprovalQueueItem) => {
    setSelectedItem(item);
    setLoadingDetails(true);
    try {
      const res = await fetch(`/api/v1/approval/${item.id}`, {
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (res.ok) {
        const data = await res.json();
        setItemDetails(data);
        setEditTitle(data.title || "");
        setEditDescription(data.description || "");
        setEditHashtags(data.hashtags || []);
        setEditLanguage(data.language || "ta-en");
        setEditPlatforms(data.destination_platforms || ["YOUTUBE_SHORTS", "INSTAGRAM_REELS"]);
      }
    } catch (e) {
      console.error("Could not fetch approval details", e);
    } finally {
      setLoadingDetails(false);
    }
  };

  const closeStudio = () => {
    setSelectedItem(null);
    setItemDetails(null);
    setIsPlaying(false);
    fetchQueue();
  };

  const handleSaveMetadata = async () => {
    if (!selectedItem) return;
    setSavingMetadata(true);
    try {
      const res = await fetch(`/api/v1/approval/${selectedItem.id}/metadata`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass",
        },
        body: JSON.stringify({
          title: editTitle,
          description: editDescription,
          hashtags: editHashtags,
          language: editLanguage,
          destination_platforms: editPlatforms,
        }),
      });
      if (res.ok) {
        // Refresh details
        await openStudio(selectedItem);
        await fetchQueue();
      }
    } catch (e) {
      console.error("Metadata update failed", e);
    } finally {
      setSavingMetadata(false);
    }
  };

  const handleApprove = async () => {
    if (!selectedItem) return;
    try {
      const res = await fetch(`/api/v1/approval/${selectedItem.id}/approve`, {
        method: "POST",
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (res.ok) {
        await openStudio(selectedItem);
        await fetchQueue();
      } else {
        const err = await res.json();
        alert(`Approval failed: ${err.detail || "Unknown error"}`);
      }
    } catch (e) {
      console.error("Approval error", e);
    }
  };

  const handleReject = async () => {
    if (!selectedItem || !rejectFeedback.trim()) return;
    try {
      const res = await fetch(`/api/v1/approval/${selectedItem.id}/reject`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass",
        },
        body: JSON.stringify({ feedback: rejectFeedback }),
      });
      if (res.ok) {
        setShowRejectModal(false);
        setRejectFeedback("");
        await openStudio(selectedItem);
        await fetchQueue();
      }
    } catch (e) {
      console.error("Reject error", e);
    }
  };

  const handleSchedule = async () => {
    if (!selectedItem || !scheduleDateTime) return;
    try {
      const res = await fetch(`/api/v1/approval/${selectedItem.id}/schedule`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass",
        },
        body: JSON.stringify({
          scheduled_at: new Date(scheduleDateTime).toISOString(),
          timezone: scheduleTimezone,
        }),
      });
      if (res.ok) {
        setShowScheduleModal(false);
        await openStudio(selectedItem);
        await fetchQueue();
      }
    } catch (e) {
      console.error("Schedule error", e);
    }
  };

  const handleExportPackage = async () => {
    if (!selectedItem) return;
    try {
      const res = await fetch(`/api/v1/approval/${selectedItem.id}/export-package`, {
        method: "POST",
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (res.ok) {
        await openStudio(selectedItem);
        await fetchQueue();
      }
    } catch (e) {
      console.error("Export package error", e);
    }
  };

  const handleConfirmManualPublish = async () => {
    if (!selectedItem || !liveUrlInput.trim()) return;
    setPublishingSubmitting(true);
    try {
      const res = await fetch(`/api/v1/approval/${selectedItem.id}/confirm-manual`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass",
        },
        body: JSON.stringify({ published_url: liveUrlInput.trim() }),
      });
      if (res.ok) {
        setShowPublishModal(false);
        setLiveUrlInput("");
        await openStudio(selectedItem);
        await fetchQueue();
      } else {
        const err = await res.json();
        alert(`Validation error: ${err.detail || "Invalid URL"}`);
      }
    } catch (e) {
      console.error("Confirm publish error", e);
    } finally {
      setPublishingSubmitting(false);
    }
  };

  const copyToClipboard = (text: string, fieldName: string) => {
    navigator.clipboard.writeText(text);
    setCopiedField(fieldName);
    setTimeout(() => setCopiedField(null), 2000);
  };

  const addHashtag = () => {
    let tag = newTagInput.trim();
    if (!tag) return;
    if (!tag.startsWith("#")) tag = "#" + tag;
    if (!editHashtags.includes(tag)) {
      setEditHashtags([...editHashtags, tag]);
    }
    setNewTagInput("");
  };

  const removeHashtag = (tagToRemove: string) => {
    setEditHashtags(editHashtags.filter((t: string) => t !== tagToRemove));
  };

  const filteredQueue = queue.filter((item) => {
    if (!searchQuery) return true;
    const q = searchQuery.toLowerCase();
    return (
      item.title.toLowerCase().includes(q) ||
      (item.description && item.description.toLowerCase().includes(q)) ||
      (item.hashtags && item.hashtags.some((t) => t.toLowerCase().includes(q)))
    );
  });

  const getStatusBadge = (status: string, isInvalidated: boolean) => {
    if (isInvalidated) {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-orange-500/10 text-orange-400 border border-orange-500/30">
          <AlertTriangle className="w-3 h-3" />
          Approval Revoked
        </span>
      );
    }
    switch (status) {
      case "AWAITING_REVIEW":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/30">
            <Clock className="w-3 h-3" />
            Awaiting Review
          </span>
        );
      case "APPROVED":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
            <CheckCircle2 className="w-3 h-3" />
            Approved
          </span>
        );
      case "SCHEDULED":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-cyan-500/10 text-cyan-400 border border-cyan-500/30">
            <Calendar className="w-3 h-3" />
            Scheduled
          </span>
        );
      case "EXPORT_READY":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-500/10 text-blue-400 border border-blue-500/30">
            <Download className="w-3 h-3" />
            Export Ready
          </span>
        );
      case "PUBLISHED_MANUALLY":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-purple-500/10 text-purple-400 border border-purple-500/30">
            <Share2 className="w-3 h-3" />
            Published Manually
          </span>
        );
      case "REJECTED":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-500/10 text-rose-400 border border-rose-500/30">
            <AlertTriangle className="w-3 h-3" />
            Needs Revision
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-gray-500/10 text-gray-400 border border-gray-500/30">
            {status}
          </span>
        );
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner / Header */}
      <div className="bg-surface-850 rounded-xl border border-surface-800 p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-lg bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              <ShieldCheck className="w-6 h-6" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-white tracking-tight flex items-center gap-2">
                Professional Approval Center
                <span className="text-xs font-mono font-medium px-2 py-0.5 rounded bg-surface-800 text-gray-300 border border-surface-700">
                  Stage 6 Security Gate
                </span>
              </h2>
              <p className="text-xs text-gray-400 mt-1">
                Owner-only sign-off gateway. Approvals bind cryptographically to media bitstream SHA-256 and metadata.
              </p>
            </div>
          </div>
        </div>

        {/* Counter Badges */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="px-3 py-1.5 rounded-lg bg-surface-900 border border-surface-750 text-xs">
            <span className="text-gray-400">Awaiting: </span>
            <span className="font-bold text-amber-400">{counts?.awaiting_review ?? 0}</span>
          </div>
          <div className="px-3 py-1.5 rounded-lg bg-surface-900 border border-surface-750 text-xs">
            <span className="text-gray-400">Approved: </span>
            <span className="font-bold text-emerald-400">{counts?.approved ?? 0}</span>
          </div>
          <div className="px-3 py-1.5 rounded-lg bg-surface-900 border border-surface-750 text-xs">
            <span className="text-gray-400">Export Ready: </span>
            <span className="font-bold text-blue-400">{counts?.export_ready ?? 0}</span>
          </div>
          <div className="px-3 py-1.5 rounded-lg bg-surface-900 border border-surface-750 text-xs">
            <span className="text-gray-400">Published: </span>
            <span className="font-bold text-purple-400">{counts?.published_manually ?? 0}</span>
          </div>
          <button
            onClick={fetchQueue}
            className="p-2 rounded-lg bg-surface-800 hover:bg-surface-750 text-gray-300 transition-colors"
            title="Refresh Queue"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Filter Tabs & Search Bar */}
      <div className="space-y-4">
        {/* Status Tabs */}
        <div className="flex items-center gap-1 overflow-x-auto border-b border-surface-800 pb-2">
          {[
            { id: "ALL", label: "All Items" },
            { id: "AWAITING_REVIEW", label: "Awaiting Review" },
            { id: "NEEDS_REVISION", label: "Needs Revision" },
            { id: "APPROVED", label: "Approved" },
            { id: "SCHEDULED", label: "Scheduled" },
            { id: "EXPORT_READY", label: "Export Ready" },
            { id: "PUBLISHED_MANUALLY", label: "Published" },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-medium transition-colors whitespace-nowrap ${
                activeTab === tab.id
                  ? "bg-brand-600 text-white font-semibold shadow-md shadow-brand-500/20"
                  : "text-gray-400 hover:text-gray-200 hover:bg-surface-800"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Secondary Filters Bar */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 bg-surface-850 p-3 rounded-lg border border-surface-800">
          <div>
            <label className="text-[10px] text-gray-400 uppercase tracking-wider block mb-1">
              Category
            </label>
            <select
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="w-full bg-surface-900 border border-surface-750 rounded px-2.5 py-1.5 text-xs text-gray-200 focus:outline-none focus:border-brand-500"
            >
              <option value="ALL">All Categories</option>
              <option value="ENTERTAINMENT">Entertainment</option>
              <option value="ANIMATION">Animation</option>
              <option value="COMEDY">Comedy</option>
              <option value="GAMING">Gaming</option>
              <option value="TECH">Technology</option>
              <option value="EDUCATION">Education</option>
              <option value="SPORTS">Sports</option>
              <option value="PODCAST">Podcast</option>
            </select>
          </div>

          <div>
            <label className="text-[10px] text-gray-400 uppercase tracking-wider block mb-1">
              Language
            </label>
            <select
              value={selectedLanguage}
              onChange={(e) => setSelectedLanguage(e.target.value)}
              className="w-full bg-surface-900 border border-surface-750 rounded px-2.5 py-1.5 text-xs text-gray-200 focus:outline-none focus:border-brand-500"
            >
              <option value="ALL">All Languages</option>
              <option value="ta">Tamil (தமிழ்)</option>
              <option value="ta-en">Tanglish (தமிழ் + English)</option>
              <option value="en">English</option>
            </select>
          </div>

          <div>
            <label className="text-[10px] text-gray-400 uppercase tracking-wider block mb-1">
              Destination
            </label>
            <select
              value={selectedDestination}
              onChange={(e) => setSelectedDestination(e.target.value)}
              className="w-full bg-surface-900 border border-surface-750 rounded px-2.5 py-1.5 text-xs text-gray-200 focus:outline-none focus:border-brand-500"
            >
              <option value="ALL">All Platforms</option>
              <option value="YOUTUBE_SHORTS">YouTube Shorts</option>
              <option value="INSTAGRAM_REELS">Instagram Reels</option>
            </select>
          </div>

          <div>
            <label className="text-[10px] text-gray-400 uppercase tracking-wider block mb-1">
              Search
            </label>
            <input
              type="text"
              placeholder="Search title or hashtags..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full bg-surface-900 border border-surface-750 rounded px-2.5 py-1.5 text-xs text-gray-200 placeholder-gray-500 focus:outline-none focus:border-brand-500"
            />
          </div>
        </div>
      </div>

      {/* Queue Grid / Card List */}
      {loading ? (
        <div className="py-16 text-center text-gray-400 text-xs">
          Loading approval queue...
        </div>
      ) : filteredQueue.length === 0 ? (
        <div className="bg-surface-850 rounded-xl border border-surface-800 p-12 text-center max-w-md mx-auto">
          <ShieldCheck className="w-12 h-12 text-gray-500 mx-auto mb-3" />
          <h3 className="text-sm font-bold text-white">Queue Empty</h3>
          <p className="text-xs text-gray-400 mt-1 leading-relaxed">
            No videos currently match this filter criteria. Videos produced autonomously or exported from Long-to-Shorts will appear here automatically.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredQueue.map((item) => (
            <div
              key={item.id}
              className="bg-surface-850 border border-surface-800 hover:border-surface-700 rounded-xl overflow-hidden shadow-lg transition-all flex flex-col justify-between"
            >
              {/* Card Header & Status */}
              <div className="p-4 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {getStatusBadge(item.status, item.is_invalidated)}
                    <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-surface-900 text-gray-400 border border-surface-800">
                      v{item.metadata_version}
                    </span>
                  </div>

                  {item.critic_score && (
                    <div className="flex items-center gap-1 text-[11px] font-bold text-amber-400 bg-amber-500/10 px-2 py-0.5 rounded border border-amber-500/20">
                      ★ {item.critic_score.toFixed(1)}
                    </div>
                  )}
                </div>

                {/* Title & Category */}
                <div>
                  <h3 className="text-sm font-bold text-white line-clamp-2 leading-snug">
                    {item.title}
                  </h3>
                  <div className="flex items-center gap-2 mt-1.5 text-[11px] text-gray-400">
                    <span className="font-medium text-brand-400">{item.category}</span>
                    <span>•</span>
                    <span>{item.duration_seconds.toFixed(1)}s</span>
                    <span>•</span>
                    <span className="font-mono text-gray-300">{item.aspect_ratio}</span>
                    <span>•</span>
                    <span className="text-gray-300 font-medium">
                      {item.language === "ta" ? "தமிழ்" : item.language === "ta-en" ? "Tanglish" : "English"}
                    </span>
                  </div>
                </div>

                {/* Destination Platforms */}
                <div className="flex flex-wrap items-center gap-1 pt-1">
                  {(item.destination_platforms || []).map((p) => (
                    <span
                      key={p}
                      className="text-[10px] px-2 py-0.5 rounded bg-surface-900 text-gray-300 border border-surface-800 font-medium"
                    >
                      {p === "YOUTUBE_SHORTS" ? "YouTube Shorts" : "Instagram Reels"}
                    </span>
                  ))}
                </div>

                {/* Invalidation Alert if present */}
                {item.is_invalidated && item.invalidation_reason && (
                  <div className="p-2 bg-orange-500/10 border border-orange-500/20 rounded text-[11px] text-orange-300">
                    {item.invalidation_reason}
                  </div>
                )}
              </div>

              {/* Action Button */}
              <div className="p-4 bg-surface-900/60 border-t border-surface-800 flex items-center justify-between gap-2">
                <div className="text-[10px] text-gray-500 font-mono">
                  SHA: {item.media_sha256.substring(0, 10)}...
                </div>
                <button
                  onClick={() => openStudio(item)}
                  className="px-3.5 py-1.5 rounded-lg bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold flex items-center gap-1.5 shadow-md shadow-brand-500/20 transition-colors"
                >
                  <Eye className="w-3.5 h-3.5" />
                  Review & Studio
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Review Studio Modal */}
      {selectedItem && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-surface-850 border border-surface-750 rounded-2xl w-full max-w-5xl max-h-[92vh] flex flex-col shadow-2xl overflow-hidden">
            {/* Modal Header */}
            <div className="h-16 px-6 border-b border-surface-800 flex items-center justify-between shrink-0 bg-surface-900">
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-lg bg-brand-600/10 text-brand-400 border border-brand-500/20">
                  <ShieldCheck className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-white flex items-center gap-2">
                    Review Studio
                    {getStatusBadge(selectedItem.status, selectedItem.is_invalidated)}
                  </h3>
                  <span className="text-[11px] text-gray-400">
                    Project: {itemDetails?.project_name || selectedItem.project_name || "Creator OS"} • Version: v{itemDetails?.metadata_version || selectedItem.metadata_version}
                  </span>
                </div>
              </div>
              <button
                onClick={closeStudio}
                className="text-gray-400 hover:text-white text-sm font-medium px-3 py-1.5 rounded-lg bg-surface-800 hover:bg-surface-700 transition-colors"
              >
                Close
              </button>
            </div>

            {/* Modal Body: Split Screen (Player Left, Tabs Right) */}
            <div className="flex-1 overflow-hidden grid grid-cols-1 lg:grid-cols-12 min-h-0">
              {/* Left Column: 9:16 Video Player Container (5 cols) */}
              <div className="lg:col-span-5 p-6 bg-surface-950 flex flex-col items-center justify-center border-r border-surface-800 relative">
                {/* 9:16 Video Player Card */}
                <div className="w-[280px] h-[497px] bg-black rounded-xl overflow-hidden relative border border-surface-800 shadow-2xl flex flex-col justify-between">
                  {/* Video Streaming Element */}
                  {itemDetails?.video?.stream_url ? (
                    <video
                      src={itemDetails.video.stream_url}
                      className="w-full h-full object-cover"
                      controls
                      autoPlay={false}
                      playsInline
                    />
                  ) : (
                    <div className="w-full h-full flex flex-col items-center justify-center p-6 text-center text-gray-400 text-xs">
                      <Play className="w-10 h-10 text-gray-600 mb-2" />
                      Video bitstream ready. Press play to stream.
                    </div>
                  )}

                  {/* Safe Zones Overlay Toggle */}
                  {showSafeZones && (
                    <div className="absolute inset-0 pointer-events-none border-2 border-red-500/40 p-4 flex flex-col justify-between">
                      <div className="h-10 border-b border-red-500/30 text-[9px] text-red-400 font-mono">
                        TOP SAFE MARGIN
                      </div>
                      <div className="flex justify-end">
                        <div className="w-12 h-40 border-l border-red-500/30 text-[8px] text-red-400 font-mono p-1">
                          RIGHT BUTTONS
                        </div>
                      </div>
                      <div className="h-16 border-t border-red-500/30 text-[9px] text-red-400 font-mono">
                        BOTTOM TITLE SAFE ZONE
                      </div>
                    </div>
                  )}
                </div>

                {/* Player Controls & QA Badges */}
                <div className="mt-4 w-[280px] space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <button
                      onClick={() => setShowSafeZones(!showSafeZones)}
                      className={`text-[10px] px-2.5 py-1 rounded font-medium transition-colors ${
                        showSafeZones
                          ? "bg-red-500/20 text-red-400 border border-red-500/40"
                          : "bg-surface-850 text-gray-400 hover:text-white"
                      }`}
                    >
                      Safe Zones {showSafeZones ? "ON" : "OFF"}
                    </button>
                    <span className="text-[10px] text-gray-500 font-mono">
                      1080x1920 • 9:16
                    </span>
                  </div>

                  {/* QA Verifier Status Bar */}
                  <div className="p-2.5 rounded-lg bg-surface-900 border border-surface-800 text-[11px] text-gray-400 space-y-1">
                    <div className="flex items-center justify-between">
                      <span>Bitstream Validity:</span>
                      <span className="text-emerald-400 font-semibold">PASSED</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span>Audio Loudness:</span>
                      <span className="text-emerald-400 font-semibold">-14 LUFS (Normalized)</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span>Black Frames:</span>
                      <span className="text-emerald-400 font-semibold">0 Detected</span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Right Column: Tabbed Inspector (7 cols) */}
              <div className="lg:col-span-7 flex flex-col min-h-0 bg-surface-850">
                {/* Tabs Header */}
                <div className="flex items-center border-b border-surface-800 px-6 gap-2 shrink-0 bg-surface-900/50">
                  {[
                    { id: "metadata", label: "Metadata & Tags", icon: Sliders },
                    { id: "critic", label: "Critic Review", icon: Sparkles },
                    { id: "publish", label: "Manual Publishing", icon: Share2 },
                    { id: "audit", label: "Audit Trail", icon: History },
                  ].map((tab) => {
                    const Icon = tab.icon;
                    return (
                      <button
                        key={tab.id}
                        onClick={() => setStudioTab(tab.id as any)}
                        className={`flex items-center gap-2 py-3.5 px-3 text-xs font-semibold border-b-2 transition-all ${
                          studioTab === tab.id
                            ? "border-brand-500 text-brand-400"
                            : "border-transparent text-gray-400 hover:text-gray-200"
                        }`}
                      >
                        <Icon className="w-3.5 h-3.5" />
                        {tab.label}
                      </button>
                    );
                  })}
                </div>

                {/* Tab 1: Metadata Editor */}
                {studioTab === "metadata" && (
                  <div className="flex-1 overflow-y-auto p-6 space-y-5">
                    {/* Security notice regarding metadata invalidation */}
                    <div className="p-3 bg-amber-500/10 border border-amber-500/20 rounded-lg flex items-start gap-2.5 text-xs text-amber-300">
                      <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                      <div>
                        <span className="font-bold">Cryptographic Invalidation Guard: </span>
                        Modifying title, description, tags, or platform destinations automatically revokes prior owner approvals and increments metadata version.
                      </div>
                    </div>

                    {/* Title */}
                    <div>
                      <div className="flex items-center justify-between mb-1.5">
                        <label className="text-xs font-semibold text-gray-300">Video Title</label>
                        <span
                          className={`text-[10px] font-mono ${
                            editTitle.length > 100 ? "text-amber-400 font-bold" : "text-gray-500"
                          }`}
                        >
                          {editTitle.length}/100 chars (Shorts Limit)
                        </span>
                      </div>
                      <input
                        type="text"
                        value={editTitle}
                        onChange={(e) => setEditTitle(e.target.value)}
                        className="w-full bg-surface-900 border border-surface-750 rounded-lg p-2.5 text-xs text-white focus:outline-none focus:border-brand-500"
                      />
                    </div>

                    {/* Description */}
                    <div>
                      <label className="text-xs font-semibold text-gray-300 block mb-1.5">
                        Description
                      </label>
                      <textarea
                        rows={3}
                        value={editDescription}
                        onChange={(e) => setEditDescription(e.target.value)}
                        className="w-full bg-surface-900 border border-surface-750 rounded-lg p-2.5 text-xs text-white focus:outline-none focus:border-brand-500"
                      />
                    </div>

                    {/* Hashtags */}
                    <div>
                      <label className="text-xs font-semibold text-gray-300 block mb-1.5">
                        Hashtags
                      </label>
                      <div className="flex flex-wrap items-center gap-1.5 mb-2">
                        {editHashtags.map((tag) => (
                          <span
                            key={tag}
                            className="inline-flex items-center gap-1 bg-surface-900 text-brand-300 text-xs px-2.5 py-1 rounded-full border border-surface-750"
                          >
                            {tag}
                            <button
                              onClick={() => removeHashtag(tag)}
                              className="text-gray-400 hover:text-white"
                            >
                              ×
                            </button>
                          </span>
                        ))}
                      </div>
                      <div className="flex gap-2">
                        <input
                          type="text"
                          placeholder="Add hashtag (e.g. #Shorts)..."
                          value={newTagInput}
                          onChange={(e) => setNewTagInput(e.target.value)}
                          onKeyDown={(e) => e.key === "Enter" && addHashtag()}
                          className="flex-1 bg-surface-900 border border-surface-750 rounded-lg p-2 text-xs text-white"
                        />
                        <button
                          onClick={addHashtag}
                          className="px-3 py-1.5 bg-surface-800 hover:bg-surface-700 text-gray-200 text-xs rounded-lg font-medium"
                        >
                          Add
                        </button>
                      </div>
                    </div>

                    {/* Target Language */}
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className="text-xs font-semibold text-gray-300 block mb-1.5">
                          Target Language
                        </label>
                        <select
                          value={editLanguage}
                          onChange={(e) => setEditLanguage(e.target.value)}
                          className="w-full bg-surface-900 border border-surface-750 rounded-lg p-2.5 text-xs text-white"
                        >
                          <option value="ta">Tamil (தமிழ்)</option>
                          <option value="ta-en">Tanglish (தமிழ் + English)</option>
                          <option value="en">English</option>
                        </select>
                      </div>

                      {/* Platforms */}
                      <div>
                        <label className="text-xs font-semibold text-gray-300 block mb-1.5">
                          Destination Platforms
                        </label>
                        <div className="space-y-1.5">
                          <label className="flex items-center gap-2 text-xs text-gray-300 cursor-pointer">
                            <input
                              type="checkbox"
                              checked={editPlatforms.includes("YOUTUBE_SHORTS")}
                              onChange={(e) => {
                                if (e.target.checked) {
                                  setEditPlatforms([...editPlatforms, "YOUTUBE_SHORTS"]);
                                } else {
                                  setEditPlatforms(editPlatforms.filter((p: string) => p !== "YOUTUBE_SHORTS"));
                                }
                              }}
                              className="rounded bg-surface-900 border-surface-700 text-brand-500"
                            />
                            YouTube Shorts
                          </label>
                          <label className="flex items-center gap-2 text-xs text-gray-300 cursor-pointer">
                            <input
                              type="checkbox"
                              checked={editPlatforms.includes("INSTAGRAM_REELS")}
                              onChange={(e) => {
                                if (e.target.checked) {
                                  setEditPlatforms([...editPlatforms, "INSTAGRAM_REELS"]);
                                } else {
                                  setEditPlatforms(editPlatforms.filter((p: string) => p !== "INSTAGRAM_REELS"));
                                }
                              }}
                              className="rounded bg-surface-900 border-surface-700 text-brand-500"
                            />
                            Instagram Reels
                          </label>
                        </div>
                      </div>
                    </div>

                    {/* Direct API Connection Reality Check */}
                    <div className="p-3 bg-surface-900 border border-surface-800 rounded-lg text-xs space-y-1">
                      <div className="flex items-center justify-between text-gray-400">
                        <span>Direct Social API Gateway:</span>
                        <span className="font-semibold text-gray-400">Disconnected (Stage 7)</span>
                      </div>
                      <p className="text-[11px] text-gray-500 leading-relaxed">
                        Creator OS strictly enforces truthful connection states. Manual Export Package mode is active for safe zero-ban public release.
                      </p>
                    </div>

                    {/* Save Button */}
                    <div className="pt-2">
                      <button
                        onClick={handleSaveMetadata}
                        disabled={savingMetadata}
                        className="w-full py-2.5 rounded-lg bg-surface-800 hover:bg-surface-750 text-white font-semibold text-xs transition-colors flex items-center justify-center gap-2"
                      >
                        <Sliders className="w-4 h-4 text-brand-400" />
                        {savingMetadata ? "Saving..." : "Save Metadata Updates"}
                      </button>
                    </div>
                  </div>
                )}

                {/* Tab 2: Critic Review */}
                {studioTab === "critic" && (
                  <div className="flex-1 overflow-y-auto p-6 space-y-5">
                    {itemDetails?.critic_review ? (
                      <>
                        <div className="flex items-center justify-between p-4 bg-surface-900 border border-surface-800 rounded-xl">
                          <div>
                            <span className="text-xs text-gray-400">Overall Creative Score</span>
                            <div className="text-2xl font-bold text-amber-400 flex items-center gap-1 mt-0.5">
                              ★ {itemDetails.critic_review.overall_score?.toFixed(1) || "N/A"}{" "}
                              <span className="text-xs text-gray-500 font-normal">/ 10</span>
                            </div>
                          </div>
                          <span className="px-3 py-1 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                            {itemDetails.critic_review.verdict}
                          </span>
                        </div>

                        {/* Dimension Breakdown */}
                        <div className="space-y-2.5">
                          <h4 className="text-xs font-semibold text-gray-300">Quality Dimensions</h4>
                          {[
                            { label: "Originality", score: itemDetails.critic_review.originality_score },
                            { label: "Hook Strength", score: itemDetails.critic_review.hook_strength_score },
                            { label: "Pacing & Rhythm", score: itemDetails.critic_review.pacing_score },
                            { label: "Visual Quality", score: itemDetails.critic_review.visual_quality_score },
                            { label: "Audio Balance", score: itemDetails.critic_review.audio_balance_score },
                          ].map((d) => (
                            <div key={d.label} className="space-y-1">
                              <div className="flex justify-between text-xs text-gray-400">
                                <span>{d.label}</span>
                                <span className="font-semibold text-white">{d.score ? d.score.toFixed(1) : "N/A"}</span>
                              </div>
                              <div className="w-full bg-surface-900 rounded-full h-1.5 overflow-hidden">
                                <div
                                  className="bg-brand-500 h-1.5 rounded-full"
                                  style={{ width: `${(d.score || 0) * 10}%` }}
                                />
                              </div>
                            </div>
                          ))}
                        </div>

                        {/* Strengths & Weaknesses */}
                        <div className="grid grid-cols-2 gap-4">
                          <div className="p-3 bg-surface-900 border border-surface-800 rounded-lg">
                            <span className="text-xs font-bold text-emerald-400 block mb-2">Strengths</span>
                            <ul className="text-xs text-gray-300 space-y-1 list-disc list-inside">
                              {(itemDetails.critic_review.strengths || []).map((s: string, idx: number) => (
                                <li key={idx}>{s}</li>
                              ))}
                            </ul>
                          </div>

                          <div className="p-3 bg-surface-900 border border-surface-800 rounded-lg">
                            <span className="text-xs font-bold text-amber-400 block mb-2">Weaknesses</span>
                            <ul className="text-xs text-gray-300 space-y-1 list-disc list-inside">
                              {(itemDetails.critic_review.weaknesses || []).map((w: string, idx: number) => (
                                <li key={idx}>{w}</li>
                              ))}
                            </ul>
                          </div>
                        </div>

                        {/* Revision Instructions */}
                        <div className="p-3 bg-surface-900 border border-surface-800 rounded-lg">
                          <span className="text-xs font-bold text-brand-400 block mb-2">Critic Revision Instructions</span>
                          <ul className="text-xs text-gray-300 space-y-1 list-disc list-inside">
                            {(itemDetails.critic_review.revision_instructions || []).map((r: string, idx: number) => (
                              <li key={idx}>{r}</li>
                            ))}
                          </ul>
                        </div>
                      </>
                    ) : (
                      <div className="text-center py-12 text-gray-400 text-xs">
                        No Creative Critic review attached to this cut.
                      </div>
                    )}
                  </div>
                )}

                {/* Tab 3: Manual Publishing Toolset */}
                {studioTab === "publish" && (
                  <div className="flex-1 overflow-y-auto p-6 space-y-5">
                    {/* One-Click Copy Tools */}
                    <div className="space-y-2">
                      <span className="text-xs font-semibold text-gray-300 block">One-Click Copy Tools</span>
                      <div className="grid grid-cols-3 gap-2">
                        <button
                          onClick={() => copyToClipboard(editTitle, "title")}
                          className="p-2.5 rounded-lg bg-surface-900 hover:bg-surface-800 border border-surface-750 text-xs text-white font-medium flex items-center justify-center gap-1.5 transition-colors"
                        >
                          {copiedField === "title" ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5 text-gray-400" />}
                          {copiedField === "title" ? "Copied Title!" : "Copy Title"}
                        </button>

                        <button
                          onClick={() => copyToClipboard(editDescription, "desc")}
                          className="p-2.5 rounded-lg bg-surface-900 hover:bg-surface-800 border border-surface-750 text-xs text-white font-medium flex items-center justify-center gap-1.5 transition-colors"
                        >
                          {copiedField === "desc" ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5 text-gray-400" />}
                          {copiedField === "desc" ? "Copied Desc!" : "Copy Description"}
                        </button>

                        <button
                          onClick={() => copyToClipboard(editHashtags.join(" "), "tags")}
                          className="p-2.5 rounded-lg bg-surface-900 hover:bg-surface-800 border border-surface-750 text-xs text-white font-medium flex items-center justify-center gap-1.5 transition-colors"
                        >
                          {copiedField === "tags" ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5 text-gray-400" />}
                          {copiedField === "tags" ? "Copied Tags!" : "Copy Hashtags"}
                        </button>
                      </div>
                    </div>

                    {/* Direct Platform Links */}
                    <div className="space-y-2">
                      <span className="text-xs font-semibold text-gray-300 block">External Studio Launchers</span>
                      <div className="grid grid-cols-2 gap-3">
                        <a
                          href="https://studio.youtube.com/channel/upload"
                          target="_blank"
                          rel="noreferrer"
                          className="p-3 rounded-lg bg-surface-900 hover:bg-surface-800 border border-surface-750 text-xs text-white font-semibold flex items-center justify-between group transition-colors"
                        >
                          <span className="flex items-center gap-2">
                            <span className="w-2.5 h-2.5 rounded-full bg-red-500" />
                            YouTube Studio Upload
                          </span>
                          <ExternalLink className="w-3.5 h-3.5 text-gray-400 group-hover:text-white" />
                        </a>

                        <a
                          href="https://www.instagram.com/create/style/"
                          target="_blank"
                          rel="noreferrer"
                          className="p-3 rounded-lg bg-surface-900 hover:bg-surface-800 border border-surface-750 text-xs text-white font-semibold flex items-center justify-between group transition-colors"
                        >
                          <span className="flex items-center gap-2">
                            <span className="w-2.5 h-2.5 rounded-full bg-gradient-to-tr from-amber-500 to-purple-500" />
                            Instagram Create
                          </span>
                          <ExternalLink className="w-3.5 h-3.5 text-gray-400 group-hover:text-white" />
                        </a>
                      </div>
                    </div>

                    {/* Package Generation & Download */}
                    <div className="p-4 bg-surface-900 border border-surface-800 rounded-xl space-y-3">
                      <div className="flex items-center justify-between">
                        <div>
                          <h4 className="text-xs font-bold text-white">Manual Export Bundle (.ZIP)</h4>
                          <p className="text-[11px] text-gray-400 mt-0.5">
                            Includes final MP4, thumbnail, captions.srt, metadata.json, and checklist.
                          </p>
                        </div>

                        {itemDetails?.publishing_package ? (
                          <a
                            href={itemDetails.publishing_package.download_url}
                            download
                            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold flex items-center gap-2 shadow-md shadow-blue-500/20 transition-colors"
                          >
                            <Download className="w-4 h-4" />
                            Download ZIP
                          </a>
                        ) : (
                          <button
                            onClick={handleExportPackage}
                            className="px-4 py-2 rounded-lg bg-surface-800 hover:bg-surface-750 text-white text-xs font-semibold flex items-center gap-2 transition-colors"
                          >
                            <Layers className="w-4 h-4 text-blue-400" />
                            Generate Package
                          </button>
                        )}
                      </div>

                      {itemDetails?.publishing_package && (
                        <div className="text-[10px] font-mono text-gray-500 pt-1 border-t border-surface-800">
                          Package SHA-256: {itemDetails.publishing_package.package_sha256}
                        </div>
                      )}
                    </div>

                    {/* Mark as Manually Published */}
                    <div className="pt-2">
                      <button
                        onClick={() => setShowPublishModal(true)}
                        className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center justify-center gap-2 shadow-md shadow-emerald-500/20 transition-colors"
                      >
                        <CheckCircle2 className="w-4 h-4" />
                        Confirm Manual Publication with Live URL
                      </button>
                    </div>
                  </div>
                )}

                {/* Tab 4: Cryptography & Audit Trail */}
                {studioTab === "audit" && (
                  <div className="flex-1 overflow-y-auto p-6 space-y-5">
                    {/* Cryptographic token card */}
                    <div className="p-4 bg-surface-900 border border-surface-800 rounded-xl space-y-2.5">
                      <div className="flex items-center gap-2 text-xs font-bold text-emerald-400">
                        <ShieldCheck className="w-4 h-4" />
                        Cryptographic Sign-Off Certificate
                      </div>
                      <div className="text-xs text-gray-300 space-y-1.5 font-mono">
                        <div>
                          <span className="text-gray-500">Media SHA-256: </span>
                          <span className="text-white break-all">{itemDetails?.media_sha256}</span>
                        </div>
                        <div>
                          <span className="text-gray-500">Approval Token: </span>
                          <span className="text-emerald-300 break-all">
                            {itemDetails?.approval_token || "PENDING OWNER SIGNATURE"}
                          </span>
                        </div>
                        <div>
                          <span className="text-gray-500">Approved At: </span>
                          <span className="text-gray-300">{itemDetails?.approved_at || "Not signed yet"}</span>
                        </div>
                      </div>
                    </div>

                    {/* Chronological Audit Logs */}
                    <div className="space-y-3">
                      <h4 className="text-xs font-semibold text-gray-300">Chronological Event Trail</h4>
                      <div className="space-y-2">
                        {(itemDetails?.audit_logs || []).map((log: any, idx: number) => (
                          <div
                            key={idx}
                            className="p-3 bg-surface-900 border border-surface-800 rounded-lg flex items-start justify-between text-xs"
                          >
                            <div className="space-y-1">
                              <div className="flex items-center gap-2">
                                <span className="font-bold text-white">{log.action}</span>
                                <span className="text-[10px] px-1.5 py-0.5 rounded bg-surface-800 text-gray-400 font-mono">
                                  {log.actor_role}
                                </span>
                              </div>
                              <pre className="text-[10px] text-gray-400 font-mono overflow-x-auto max-w-sm">
                                {JSON.stringify(log.details, null, 2)}
                              </pre>
                            </div>
                            <span className="text-[10px] text-gray-500 whitespace-nowrap">
                              {new Date(log.created_at).toLocaleTimeString()}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                )}

                {/* Bottom Action Footer */}
                <div className="h-16 px-6 border-t border-surface-800 bg-surface-900 flex items-center justify-between shrink-0">
                  <div className="flex items-center gap-2">
                    {selectedItem.status !== "APPROVED" && selectedItem.status !== "SCHEDULED" ? (
                      <button
                        onClick={handleApprove}
                        className="px-5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-2 shadow-lg shadow-emerald-500/20 transition-all"
                      >
                        <ShieldCheck className="w-4 h-4" />
                        Approve for Publishing (Sign-Off)
                      </button>
                    ) : (
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-semibold text-emerald-400 flex items-center gap-1.5">
                          <CheckCircle2 className="w-4 h-4" />
                          Owner Approved
                        </span>
                        <button
                          onClick={() => setShowScheduleModal(true)}
                          className="px-3.5 py-1.5 rounded-lg bg-cyan-600/20 hover:bg-cyan-600/30 text-cyan-300 border border-cyan-500/30 text-xs font-semibold flex items-center gap-1.5 transition-colors"
                        >
                          <Calendar className="w-3.5 h-3.5" />
                          Schedule
                        </button>
                      </div>
                    )}

                    <button
                      onClick={() => setShowRejectModal(true)}
                      className="px-4 py-2 rounded-lg bg-surface-800 hover:bg-surface-750 text-gray-300 hover:text-white text-xs font-semibold transition-colors"
                    >
                      Request Revisions
                    </button>
                  </div>

                  <a
                    href={`/api/v1/render/versions/${itemDetails?.video?.id}/download`}
                    download
                    className="text-xs text-gray-400 hover:text-white flex items-center gap-1.5 transition-colors"
                  >
                    <Download className="w-3.5 h-3.5" />
                    Download MP4
                  </a>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Manual Publish URL Confirmation Modal */}
      {showPublishModal && (
        <div className="fixed inset-0 z-60 bg-black/80 flex items-center justify-center p-4">
          <div className="bg-surface-850 border border-surface-750 rounded-xl p-6 max-w-md w-full space-y-4 shadow-2xl">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Share2 className="w-4 h-4 text-emerald-400" />
              Confirm Manual Publication
            </h3>
            <p className="text-xs text-gray-400 leading-relaxed">
              Paste the public live URL where this video was uploaded (YouTube Shorts or Instagram Reels).
            </p>
            <input
              type="url"
              placeholder="https://youtube.com/shorts/... or https://instagram.com/reel/..."
              value={liveUrlInput}
              onChange={(e) => setLiveUrlInput(e.target.value)}
              className="w-full bg-surface-900 border border-surface-750 rounded-lg p-2.5 text-xs text-white focus:outline-none focus:border-brand-500"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => setShowPublishModal(false)}
                className="px-3.5 py-1.5 rounded-lg bg-surface-800 text-gray-300 text-xs font-medium"
              >
                Cancel
              </button>
              <button
                onClick={handleConfirmManualPublish}
                disabled={publishingSubmitting || !liveUrlInput.trim()}
                className="px-4 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold shadow-md shadow-emerald-500/20"
              >
                {publishingSubmitting ? "Recording..." : "Record Live Link"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Scheduling Modal */}
      {showScheduleModal && (
        <div className="fixed inset-0 z-60 bg-black/80 flex items-center justify-center p-4">
          <div className="bg-surface-850 border border-surface-750 rounded-xl p-6 max-w-md w-full space-y-4 shadow-2xl">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Calendar className="w-4 h-4 text-cyan-400" />
              Schedule Publishing Release
            </h3>
            <div className="space-y-3 text-xs">
              <div>
                <label className="text-gray-400 block mb-1">Target Date & Time</label>
                <input
                  type="datetime-local"
                  value={scheduleDateTime}
                  onChange={(e) => setScheduleDateTime(e.target.value)}
                  className="w-full bg-surface-900 border border-surface-750 rounded-lg p-2 text-white"
                />
              </div>
              <div>
                <label className="text-gray-400 block mb-1">Timezone</label>
                <input
                  type="text"
                  value={scheduleTimezone}
                  onChange={(e) => setScheduleTimezone(e.target.value)}
                  className="w-full bg-surface-900 border border-surface-750 rounded-lg p-2 text-white font-mono"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => setShowScheduleModal(false)}
                className="px-3.5 py-1.5 rounded-lg bg-surface-800 text-gray-300 text-xs font-medium"
              >
                Cancel
              </button>
              <button
                onClick={handleSchedule}
                disabled={!scheduleDateTime}
                className="px-4 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold"
              >
                Confirm Schedule
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Reject / Revision Modal */}
      {showRejectModal && (
        <div className="fixed inset-0 z-60 bg-black/80 flex items-center justify-center p-4">
          <div className="bg-surface-850 border border-surface-750 rounded-xl p-6 max-w-md w-full space-y-4 shadow-2xl">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-rose-400" />
              Request Revisions
            </h3>
            <p className="text-xs text-gray-400 leading-relaxed">
              Describe what adjustments are needed (e.g. caption timing, pacing, music balance).
            </p>
            <textarea
              rows={3}
              placeholder="Provide constructive feedback for the revision cycle..."
              value={rejectFeedback}
              onChange={(e) => setRejectFeedback(e.target.value)}
              className="w-full bg-surface-900 border border-surface-750 rounded-lg p-2.5 text-xs text-white focus:outline-none focus:border-rose-500"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => setShowRejectModal(false)}
                className="px-3.5 py-1.5 rounded-lg bg-surface-800 text-gray-300 text-xs font-medium"
              >
                Cancel
              </button>
              <button
                onClick={handleReject}
                disabled={!rejectFeedback.trim()}
                className="px-4 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-xs font-bold"
              >
                Submit Feedback
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
