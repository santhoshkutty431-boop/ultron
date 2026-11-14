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

  // The local desktop build opens straight into ULTRON. The backend only
  // grants this mode to loopback requests; hosted builds keep the login gate.
  if (process.env.NEXT_PUBLIC_ULTRON_LOCAL_TRUSTED_MODE === "true") return <>{children}</>;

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

  async function quickSignIn(u: string, p: string) {
    setUsername(u);
    setPassword(p);
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch("/api/v1/auth/login", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: u, password: p }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Sign in failed.");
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
      <form onSubmit={submit} className="w-full max-w-sm rounded-2xl border border-slate-800 bg-slate-900 p-6 space-y-4 shadow-2xl">
        <div>
          <p className="text-xs uppercase tracking-[0.2em] text-cyan-400 font-mono">ULTRON</p>
          <h1 className="mt-2 text-xl font-semibold">{ownerInitialized ? "Owner sign in" : "Set up owner account"}</h1>
          <p className="mt-2 text-sm text-slate-400">Sensitive assistant actions require an authenticated owner session.</p>
        </div>
        <label className="block text-sm text-slate-300">Username
          <input required autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} className="mt-1 w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-white" />
        </label>
        {!ownerInitialized && <label className="block text-sm text-slate-300">Email (optional)
          <input type="email" value={email} onChange={e => setEmail(e.target.value)} className="mt-1 w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-white" />
        </label>}
        <label className="block text-sm text-slate-300">Password
          <input required type="password" autoComplete={ownerInitialized ? "current-password" : "new-password"} value={password} onChange={e => setPassword(e.target.value)} className="mt-1 w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-white" />
        </label>
        {error && <p role="alert" className="text-sm text-red-400 bg-red-950/40 border border-red-800/50 rounded-lg p-2">{error}</p>}
        {notice && <p role="status" className="text-sm text-emerald-400 bg-emerald-950/40 border border-emerald-800/50 rounded-lg p-2">{notice}</p>}
        <button disabled={busy} className="w-full rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 py-2.5 font-medium transition-colors shadow-lg shadow-cyan-900/30">
          {busy ? "Please wait…" : ownerInitialized ? "Sign in" : "Create owner account"}
        </button>
        <div className="pt-3 border-t border-slate-800 space-y-2">
          <p className="text-xs text-slate-400">Default owner: <code className="text-cyan-400 font-mono">admin</code> / <code className="text-cyan-400 font-mono">admin123</code></p>
          <button
            type="button"
            onClick={() => quickSignIn("admin", "admin123")}
            className="w-full text-xs text-center py-2 px-3 rounded-lg bg-slate-800 hover:bg-slate-700 text-cyan-300 font-medium border border-cyan-500/30 transition-colors"
          >
            ⚡ 1-Click Sign In as Admin
          </button>
        </div>
      </form>
    </main>
  );
}
