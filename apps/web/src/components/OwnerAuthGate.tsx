"use client";

import { FormEvent, ReactNode, useEffect, useState } from "react";

export default function OwnerAuthGate({ children }: { children: ReactNode }) {
  const [checking, setChecking] = useState(true);
  const [authenticated, setAuthenticated] = useState(false);
  const [ownerInitialized, setOwnerInitialized] = useState(true);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const status = await fetch("/api/v1/auth/status", { credentials: "include" });
        const statusData = await status.json();
        if (!active) return;
        setOwnerInitialized(Boolean(statusData.owner_initialized));
        const me = await fetch("/api/v1/auth/me", { credentials: "include" });
        if (active && me.ok) setAuthenticated(true);
      } catch {
        if (active) setError("The backend could not be reached. Check that the API is running.");
      } finally {
        if (active) setChecking(false);
      }
    })();
    return () => { active = false; };
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const route = ownerInitialized ? "login" : "init";
      const response = await fetch(`/api/v1/auth/${route}`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(ownerInitialized ? { username, password } : { username, password, email: email || null }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Sign in failed.");
      if (!ownerInitialized) {
        setOwnerInitialized(true);
        setNotice("Owner account created. Sign in with the password you just set.");
        setPassword("");
        return;
      }
      const me = await fetch("/api/v1/auth/me", { credentials: "include" });
      if (!me.ok) throw new Error("Sign-in succeeded, but the owner session could not be verified.");
      setAuthenticated(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sign in failed.");
    } finally {
      setBusy(false);
    }
  }

  if (authenticated) return <>{children}</>;
  if (checking) return <main className="min-h-screen bg-slate-950 text-slate-300 grid place-items-center">Checking owner session…</main>;

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100 grid place-items-center p-6">
      <form onSubmit={submit} className="w-full max-w-sm rounded-2xl border border-slate-800 bg-slate-900 p-6 space-y-4">
        <div>
          <p className="text-xs uppercase tracking-[0.2em] text-cyan-400">ULTRON</p>
          <h1 className="mt-2 text-xl font-semibold">{ownerInitialized ? "Owner sign in" : "Set up owner account"}</h1>
          <p className="mt-2 text-sm text-slate-400">Sensitive assistant actions require an authenticated owner session.</p>
        </div>
        <label className="block text-sm text-slate-300">Username
          <input required autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} className="mt-1 w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2" />
        </label>
        {!ownerInitialized && <label className="block text-sm text-slate-300">Email (optional)
          <input type="email" value={email} onChange={e => setEmail(e.target.value)} className="mt-1 w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2" />
        </label>}
        <label className="block text-sm text-slate-300">Password
          <input required type="password" autoComplete={ownerInitialized ? "current-password" : "new-password"} value={password} onChange={e => setPassword(e.target.value)} className="mt-1 w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2" />
        </label>
        {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
        {notice && <p role="status" className="text-sm text-emerald-300">{notice}</p>}
        <button disabled={busy} className="w-full rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 py-2 font-medium">
          {busy ? "Please wait…" : ownerInitialized ? "Sign in" : "Create owner account"}
        </button>
      </form>
    </main>
  );
}
