"use client";

import React, { useEffect, useState } from "react";
import {
  Calendar as CalendarIcon,
  Clock,
  Globe,
  Youtube,
  Instagram,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  ShieldCheck,
  RefreshCw,
} from "lucide-react";

interface CalendarEntry {
  approval_id: string;
  project_id: string;
  title: string;
  platforms: string[];
  status: string;
  visibility: string;
  scheduled_at: string;
  timezone: string;
}

export default function PublishingCalendarView() {
  const [entries, setEntries] = useState<CalendarEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [currentDate, setCurrentDate] = useState(new Date());

  const fetchCalendar = async () => {
    setLoading(true);
    try {
      const res = await fetch("http://localhost:8000/api/v1/social/calendar", {
        headers: { Authorization: "Bearer dev_token_owner_1" },
      });
      if (res.ok) {
        const data = await res.json();
        setEntries(data.entries || []);
      }
    } catch (e) {
      // Ignore network errors in local dev
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCalendar();
  }, []);

  const monthName = currentDate.toLocaleString("default", { month: "long", year: "numeric" });

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-surface-850 p-6 rounded-xl border border-surface-800">
        <div>
          <div className="flex items-center gap-2">
            <CalendarIcon className="w-5 h-5 text-brand-500" />
            <h2 className="text-lg font-bold text-white">Publishing Calendar & Schedule</h2>
          </div>
          <p className="text-xs text-gray-400 mt-1">
            Automated and manual release scheduling. All scheduled times normalized to{" "}
            <span className="text-brand-400 font-semibold">Asia/Kolkata (IST)</span>.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1.5 px-3 py-1.5 bg-surface-900 border border-surface-750 rounded-lg text-xs text-gray-300">
            <Globe className="w-3.5 h-3.5 text-brand-500" />
            <span>IST (UTC+05:30)</span>
          </div>
          <button
            onClick={fetchCalendar}
            className="p-2 bg-surface-800 hover:bg-surface-700 text-gray-300 rounded-lg text-xs transition-colors"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Month Navigation */}
      <div className="flex items-center justify-between bg-surface-850 px-6 py-3 rounded-xl border border-surface-800">
        <h3 className="text-sm font-bold text-white flex items-center gap-2">
          <Clock className="w-4 h-4 text-brand-400" />
          {monthName}
        </h3>
        <div className="flex items-center gap-1">
          <button
            onClick={() => setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() - 1, 1))}
            className="p-1.5 hover:bg-surface-750 text-gray-400 hover:text-white rounded-lg transition-colors"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>
          <button
            onClick={() => setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() + 1, 1))}
            className="p-1.5 hover:bg-surface-750 text-gray-400 hover:text-white rounded-lg transition-colors"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Scheduled Cuts List */}
      <div className="bg-surface-850 rounded-xl border border-surface-800 overflow-hidden">
        <div className="px-6 py-4 border-b border-surface-800">
          <h3 className="text-xs font-bold text-white uppercase tracking-wider">
            Scheduled Releases ({entries.length})
          </h3>
        </div>

        {loading ? (
          <div className="p-8 text-center text-xs text-gray-400">Loading schedule...</div>
        ) : entries.length === 0 ? (
          <div className="p-12 text-center">
            <CalendarIcon className="w-8 h-8 text-gray-600 mx-auto mb-2" />
            <p className="text-xs font-semibold text-gray-300">No releases scheduled for this period</p>
            <p className="text-[11px] text-gray-500 mt-1">
              Schedule approved video cuts from the Approval Center to see them in this calendar.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-surface-800">
            {entries.map((item) => (
              <div key={item.approval_id} className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div className="space-y-1.5">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-bold text-white">{item.title}</span>
                    <span
                      className={`text-[9px] px-2 py-0.5 rounded-full font-bold uppercase ${
                        item.status === "SCHEDULED"
                          ? "bg-purple-500/20 text-purple-400 border border-purple-500/30"
                          : item.status === "APPROVED"
                          ? "bg-green-500/20 text-green-400 border border-green-500/30"
                          : "bg-surface-700 text-gray-300"
                      }`}
                    >
                      {item.status}
                    </span>
                    <span className="text-[9px] px-1.5 py-0.5 rounded bg-surface-750 text-gray-400 uppercase">
                      {item.visibility}
                    </span>
                  </div>

                  <div className="flex items-center gap-4 text-xs text-gray-400">
                    <span className="flex items-center gap-1.5 text-brand-400 font-semibold">
                      <Clock className="w-3.5 h-3.5" />
                      {new Date(item.scheduled_at).toLocaleString("en-IN", {
                        timeZone: "Asia/Kolkata",
                        dateStyle: "medium",
                        timeStyle: "short",
                      })}{" "}
                      IST
                    </span>
                    <span className="text-gray-500">Timezone: {item.timezone}</span>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <div className="flex items-center gap-1.5 mr-2">
                    {item.platforms?.map((p) => (
                      <span
                        key={p}
                        className={`p-1.5 rounded-lg text-xs ${
                          p === "YOUTUBE_SHORTS"
                            ? "bg-red-500/10 text-red-400 border border-red-500/20"
                            : "bg-pink-500/10 text-pink-400 border border-pink-500/20"
                        }`}
                        title={p}
                      >
                        {p === "YOUTUBE_SHORTS" ? <Youtube className="w-3.5 h-3.5" /> : <Instagram className="w-3.5 h-3.5" />}
                      </span>
                    ))}
                  </div>

                  <a
                    href={`/approval?id=${item.approval_id}`}
                    className="flex items-center gap-1 px-3 py-1.5 bg-surface-750 hover:bg-surface-700 text-gray-200 border border-surface-700 rounded-lg text-xs transition-colors"
                  >
                    <ShieldCheck className="w-3.5 h-3.5 text-brand-400" />
                    View Approval
                  </a>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
