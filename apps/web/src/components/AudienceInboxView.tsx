"use client";

import React, { useEffect, useState } from "react";
import {
  MessageSquare,
  AlertTriangle,
  Send,
  CheckCircle2,
  Filter,
  RefreshCw,
  Sparkles,
  ShieldAlert,
  Heart,
  HelpCircle,
  Briefcase,
  ThumbsDown,
} from "lucide-react";

interface AudienceInteractionItem {
  id: string;
  platform: string;
  interaction_type: string;
  remote_item_id: string | null;
  author_username: string;
  content_text: string;
  language: string;
  category: string;
  sentiment: string;
  requires_escalation: boolean;
  escalation_reason: string | null;
  suggested_reply: string | null;
  sent_reply: string | null;
  sent_reply_at: string | null;
  status: string;
  created_at: string;
}

export default function AudienceInboxView() {
  const [interactions, setInteractions] = useState<AudienceInteractionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<string>("ALL");
  const [replyTexts, setReplyTexts] = useState<Record<string, string>>({});
  const [submittingId, setSubmittingId] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const fetchInteractions = async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await fetch("/api/v1/social/audience/interactions?limit=50", {
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (res.ok) {
        const data = await res.json();
        setInteractions(data.interactions || []);
      } else {
        setErrorMsg("Failed to load audience interactions.");
      }
    } catch (e: any) {
      setErrorMsg(e.message || "Connection error to audience service.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchInteractions();
  }, []);

  const handleSendReply = async (interactionId: string) => {
    const text = replyTexts[interactionId];
    if (!text || !text.trim()) return;

    setSubmittingId(interactionId);
    setErrorMsg(null);
    setSuccessMsg(null);

    try {
      const res = await fetch(`/api/v1/social/audience/interactions/${interactionId}/reply`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass",
        },
        body: JSON.stringify({ reply_text: text.trim() }),
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Failed to dispatch reply.");
      }

      setSuccessMsg("Reply recorded and marked as RESOLVED.");
      // Refresh interactions list
      fetchInteractions();
    } catch (err: any) {
      setErrorMsg(err.message || "Error submitting approved reply.");
    } finally {
      setSubmittingId(null);
    }
  };

  const filteredInteractions = interactions.filter((item) => {
    if (filter === "ALL") return true;
    if (filter === "ESCALATED") return item.requires_escalation;
    if (filter === "QUESTION") return item.category === "QUESTION";
    if (filter === "COMPLIMENT") return item.category === "COMPLIMENT";
    if (filter === "BUSINESS") return item.category === "BUSINESS";
    if (filter === "RESOLVED") return item.status === "RESOLVED";
    return true;
  });

  const escalatedCount = interactions.filter((i) => i.requires_escalation && i.status !== "RESOLVED").length;
  const pendingCount = interactions.filter((i) => i.status !== "RESOLVED").length;

  return (
    <div className="space-y-6">
      {/* Header Panel */}
      <div className="bg-surface-850 rounded-xl border border-surface-800 p-6 shadow-xl flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-lg bg-brand-600/20 text-brand-500 border border-brand-500/30">
              <MessageSquare className="w-6 h-6" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">Audience Inbox & Engagement Hub</h2>
              <p className="text-xs text-gray-400">
                Multi-platform read comments, sentiment classification, safety escalations, and humanized Tamil/Tanglish replies
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 bg-surface-900 border border-surface-800 rounded-lg px-3 py-1.5 text-xs">
            <span className="text-gray-400">Escalated:</span>
            <span className={`font-bold ${escalatedCount > 0 ? "text-red-400" : "text-gray-300"}`}>
              {escalatedCount}
            </span>
            <span className="text-surface-700">|</span>
            <span className="text-gray-400">Pending:</span>
            <span className="font-bold text-amber-400">{pendingCount}</span>
          </div>

          <button
            onClick={fetchInteractions}
            disabled={loading}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-surface-800 hover:bg-surface-750 text-gray-200 text-xs border border-surface-700 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Alerts */}
      {successMsg && (
        <div className="bg-emerald-950/60 border border-emerald-500/40 text-emerald-300 text-xs p-3 rounded-lg flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {errorMsg && (
        <div className="bg-red-950/60 border border-red-500/40 text-red-300 text-xs p-3 rounded-lg flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Filter Tabs */}
      <div className="flex flex-wrap gap-2 text-xs">
        {[
          { key: "ALL", label: `All (${interactions.length})` },
          { key: "ESCALATED", label: `Escalated (${escalatedCount})` },
          { key: "QUESTION", label: "Questions" },
          { key: "COMPLIMENT", label: "Compliments" },
          { key: "BUSINESS", label: "Business & Collabs" },
          { key: "RESOLVED", label: "Resolved" },
        ].map((tab) => (
          <button
            key={tab.key}
            onClick={() => setFilter(tab.key)}
            className={`px-3 py-1.5 rounded-lg font-medium transition ${
              filter === tab.key
                ? "bg-brand-600 text-white shadow-md shadow-brand-500/20"
                : "bg-surface-850 hover:bg-surface-800 text-gray-400 border border-surface-800"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Interactions Feed */}
      {loading ? (
        <div className="bg-surface-850 rounded-xl border border-surface-800 p-12 text-center text-gray-400 text-sm">
          <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2 text-brand-500" />
          Loading audience interactions...
        </div>
      ) : filteredInteractions.length === 0 ? (
        <div className="bg-surface-850 rounded-xl border border-surface-800 p-12 text-center text-gray-400 text-sm">
          <MessageSquare className="w-8 h-8 mx-auto mb-2 text-gray-600" />
          No interactions found matching filter '{filter}'.
        </div>
      ) : (
        <div className="space-y-4">
          {filteredInteractions.map((item) => {
            const isResolved = item.status === "RESOLVED";
            const replyText = replyTexts[item.id] !== undefined ? replyTexts[item.id] : item.suggested_reply || "";

            return (
              <div
                key={item.id}
                className={`bg-surface-850 rounded-xl border p-5 transition shadow-sm ${
                  item.requires_escalation && !isResolved
                    ? "border-red-500/50 bg-red-950/10"
                    : "border-surface-800 hover:border-surface-750"
                }`}
              >
                {/* Item Top Bar */}
                <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-surface-800/60">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-white text-sm">@{item.author_username}</span>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-surface-800 text-gray-300">
                      {item.platform}
                    </span>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-surface-800 text-gray-400">
                      {item.language === "ta" ? "தமிழ்" : item.language === "ta-en" ? "Tanglish" : "English"}
                    </span>
                  </div>

                  <div className="flex items-center gap-2">
                    {/* Category Badge */}
                    <span
                      className={`text-[10px] font-semibold px-2 py-0.5 rounded uppercase tracking-wider ${
                        item.category === "SENSITIVE"
                          ? "bg-red-900/40 text-red-300 border border-red-700/50"
                          : item.category === "BUSINESS"
                          ? "bg-purple-900/40 text-purple-300 border border-purple-700/50"
                          : item.category === "QUESTION"
                          ? "bg-blue-900/40 text-blue-300 border border-blue-700/50"
                          : item.category === "COMPLIMENT"
                          ? "bg-emerald-900/40 text-emerald-300 border border-emerald-700/50"
                          : "bg-gray-800 text-gray-300"
                      }`}
                    >
                      {item.category}
                    </span>

                    {/* Status Badge */}
                    <span
                      className={`text-[10px] font-semibold px-2 py-0.5 rounded uppercase ${
                        isResolved
                          ? "bg-emerald-950 text-emerald-400 border border-emerald-800/40"
                          : item.requires_escalation
                          ? "bg-red-950 text-red-400 border border-red-800/40"
                          : "bg-amber-950 text-amber-400 border border-amber-800/40"
                      }`}
                    >
                      {item.status}
                    </span>
                  </div>
                </div>

                {/* Escalation Warning */}
                {item.requires_escalation && !isResolved && (
                  <div className="mt-3 p-3 bg-red-950/40 border border-red-500/30 rounded-lg text-xs text-red-300 flex items-start gap-2">
                    <ShieldAlert className="w-4 h-4 shrink-0 text-red-400 mt-0.5" />
                    <div>
                      <span className="font-bold">Creator Escalation Required: </span>
                      {item.escalation_reason || "Sensitive topic flagged for owner manual review."}
                    </div>
                  </div>
                )}

                {/* Comment Content */}
                <div className="mt-3 text-sm text-gray-100 bg-surface-900/60 p-3 rounded-lg border border-surface-800/40">
                  {item.content_text}
                </div>

                {/* Suggested Reply / Reply Box */}
                {!isResolved ? (
                  <div className="mt-4 space-y-2">
                    <div className="flex items-center justify-between text-xs text-gray-400">
                      <span className="flex items-center gap-1.5 text-brand-400 font-medium">
                        <Sparkles className="w-3.5 h-3.5" />
                        Humanized Contextual Reply:
                      </span>
                      {item.suggested_reply && (
                        <button
                          type="button"
                          onClick={() =>
                            setReplyTexts({ ...replyTexts, [item.id]: item.suggested_reply || "" })
                          }
                          className="text-[11px] text-gray-400 hover:text-white underline transition"
                        >
                          Reset to AI Draft
                        </button>
                      )}
                    </div>

                    <div className="flex gap-2">
                      <input
                        type="text"
                        value={replyText}
                        onChange={(e) =>
                          setReplyTexts({ ...replyTexts, [item.id]: e.target.value })
                        }
                        placeholder="Type reply or customize the generated response..."
                        className="flex-1 bg-surface-900 border border-surface-700 rounded-lg px-3 py-2 text-xs text-gray-100 focus:outline-none focus:border-brand-500"
                      />
                      <button
                        onClick={() => handleSendReply(item.id)}
                        disabled={submittingId === item.id || !replyText.trim()}
                        className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-brand-600 hover:bg-brand-500 disabled:opacity-50 text-white text-xs font-semibold shadow-md shadow-brand-500/20 transition"
                      >
                        <Send className="w-3.5 h-3.5" />
                        {submittingId === item.id ? "Sending..." : "Approve & Send"}
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="mt-4 p-3 rounded-lg bg-emerald-950/20 border border-emerald-500/20 text-xs">
                    <div className="flex items-center gap-1.5 text-emerald-400 font-medium mb-1">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Dispatched Reply:
                    </div>
                    <p className="text-gray-200">{item.sent_reply}</p>
                    {item.sent_reply_at && (
                      <span className="text-[10px] text-gray-500 mt-1 block">
                        Sent at {new Date(item.sent_reply_at).toLocaleString()}
                      </span>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
