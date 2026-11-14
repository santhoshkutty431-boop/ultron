"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Clock3, RefreshCw, ShieldCheck, XCircle } from "lucide-react";

interface ActionApproval {
  approval_id: string;
  tool_id: string;
  connector_name: string;
  risk_level: string;
  parameters: unknown;
  created_at: string;
  expires_at: string;
}

export default function ActionApprovalInbox() {
  const [items, setItems] = useState<ActionApproval[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch("/api/v1/connectors/approvals", { credentials: "include" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not load pending actions.");
      setItems(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load pending actions.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  const act = async (item: ActionApproval, action: "execute" | "reject") => {
    setBusyId(item.approval_id);
    setNotice(null);
    setError(null);
    try {
      const response = await fetch(`/api/v1/connectors/approvals/${encodeURIComponent(item.approval_id)}/${action}`, {
        method: "POST", credentials: "include",
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "The approval action failed.");
      setItems((current) => current.filter((candidate) => candidate.approval_id !== item.approval_id));
      setNotice(action === "reject" ? "Action rejected." : data.success ? "Approved action executed." : `Approved action finished with status: ${data.status}.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "The approval action failed.");
      await refresh();
    } finally {
      setBusyId(null);
    }
  };

  return (
    <section className="mx-auto max-w-5xl space-y-5">
      <header className="flex items-center justify-between">
        <div>
          <p className="text-xs uppercase tracking-[0.18em] text-cyan-400">ULTRON • Governance</p>
          <h2 className="mt-1 text-xl font-bold text-white">Action Approval Inbox</h2>
          <p className="mt-1 text-sm text-gray-400">Review the connector, risk, and redacted arguments before approving a one-time action.</p>
        </div>
        <button onClick={() => void refresh()} disabled={loading} className="inline-flex items-center gap-2 rounded-lg border border-surface-700 px-3 py-2 text-xs text-gray-200 hover:bg-surface-800 disabled:opacity-50">
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
        </button>
      </header>

      {notice && <div role="status" className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-300">{notice}</div>}
      {error && <div role="alert" className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-sm text-rose-300">{error}</div>}

      {loading ? <div className="py-10 text-center text-sm text-gray-400">Loading approval requests…</div> : items.length === 0 ? (
        <div className="rounded-xl border border-surface-800 bg-surface-850 p-10 text-center">
          <CheckCircle2 className="mx-auto h-8 w-8 text-emerald-400" />
          <p className="mt-3 text-sm font-semibold text-white">No pending connector actions</p>
          <p className="mt-1 text-xs text-gray-400">New approval requests will appear here until approved, rejected, or expired.</p>
        </div>
      ) : items.map((item) => (
        <article key={item.approval_id} className="rounded-xl border border-amber-500/25 bg-surface-850 p-5 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex items-center gap-2 text-white"><ShieldCheck className="h-4 w-4 text-amber-400" /><h3 className="font-semibold">{item.connector_name}</h3></div>
              <code className="mt-1 block text-xs text-cyan-300">{item.tool_id}</code>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 font-semibold text-amber-300">{item.risk_level}</span>
              <span className="inline-flex items-center gap-1 text-gray-400"><Clock3 className="h-3.5 w-3.5" /> Expires {new Date(item.expires_at).toLocaleTimeString()}</span>
            </div>
          </div>

          <div className="rounded-lg border border-surface-700 bg-surface-900 p-3">
            <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-gray-400"><AlertTriangle className="h-3.5 w-3.5 text-amber-400" /> Exact action inputs (sensitive fields redacted)</div>
            <pre className="max-h-56 overflow-auto whitespace-pre-wrap break-words text-xs text-gray-200">{JSON.stringify(item.parameters, null, 2)}</pre>
          </div>

          <div className="flex justify-end gap-2">
            <button onClick={() => void act(item, "reject")} disabled={busyId === item.approval_id} className="inline-flex items-center gap-1.5 rounded-lg border border-surface-700 px-3 py-2 text-xs text-gray-300 hover:bg-surface-800 disabled:opacity-50">
              <XCircle className="h-3.5 w-3.5" /> Reject
            </button>
            <button onClick={() => void act(item, "execute")} disabled={busyId === item.approval_id || item.parameters === null || (typeof item.parameters === "object" && item.parameters !== null && "error" in item.parameters)} className="rounded-lg bg-amber-500 px-3 py-2 text-xs font-bold text-black hover:bg-amber-400 disabled:opacity-50">
              {busyId === item.approval_id ? "Working…" : "Approve & execute once"}
            </button>
          </div>
        </article>
      ))}
    </section>
  );
}
