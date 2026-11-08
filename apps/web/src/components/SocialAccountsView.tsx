"use client";

import React, { useEffect, useState } from "react";
import {
  Share2,
  Youtube,
  Instagram,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  Trash2,
  ExternalLink,
  ShieldCheck,
  KeyRound,
  Clock,
  Radio,
} from "lucide-react";

interface SocialAccount {
  id: string;
  platform: string;
  account_type: string;
  account_id: string;
  account_handle: string;
  account_name: string;
  profile_image_url?: string;
  status: string;
  connection_health: string;
  connection_error?: string;
  token_expires_at?: string;
  is_expired: boolean;
  last_verified_at?: string;
  created_at: string;
}

interface SystemConfigStatus {
  youtube: { configured: boolean; client_id_configured: boolean; client_secret_configured: boolean };
  instagram: { configured: boolean; app_id_configured: boolean; app_secret_configured: boolean };
}

export default function SocialAccountsView() {
  const [accounts, setAccounts] = useState<SocialAccount[]>([]);
  const [configStatus, setConfigStatus] = useState<SystemConfigStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Connect modal state
  const [connectingPlatform, setConnectingPlatform] = useState<"YOUTUBE" | "INSTAGRAM" | null>(null);
  const [authCode, setAuthCode] = useState("");
  const [callbackUri, setCallbackUri] = useState("http://localhost:3000/oauth/callback");
  const [authorizing, setAuthorizing] = useState(false);

  const fetchAccounts = async () => {
    try {
      setLoading(true);
      const res = await fetch("http://localhost:8000/api/v1/social/accounts", {
        headers: { Authorization: "Bearer dev_token_owner_1" },
      });
      if (res.ok) {
        const data = await res.json();
        setAccounts(data);
      } else {
        setError(`Failed to load accounts: HTTP ${res.status}`);
      }
    } catch (err) {
      setError("Cannot reach backend server at http://localhost:8000.");
    } finally {
      setLoading(false);
    }
  };

  const fetchConfig = async () => {
    try {
      const res = await fetch("http://localhost:8000/api/v1/social/status");
      if (res.ok) {
        const data = await res.json();
        setConfigStatus(data);
      }
    } catch (err) {
      // Ignore
    }
  };

  useEffect(() => {
    fetchAccounts();
    fetchConfig();
  }, []);

  const handleStartOAuth = async (platform: "YOUTUBE" | "INSTAGRAM") => {
    setConnectingPlatform(platform);
    setAuthorizing(true);
    setError(null);
    try {
      const endpoint =
        platform === "YOUTUBE"
          ? `http://localhost:8000/api/v1/social/oauth/youtube/authorize?redirect_uri=${encodeURIComponent(callbackUri)}`
          : `http://localhost:8000/api/v1/social/oauth/instagram/authorize?redirect_uri=${encodeURIComponent(callbackUri)}`;

      const res = await fetch(endpoint, {
        headers: { Authorization: "Bearer dev_token_owner_1" },
      });
      if (res.ok) {
        const data = await res.json();
        // In dev/mock mode or browser window, open URL
        window.open(data.authorization_url, "_blank");
      } else {
        const errJson = await res.json();
        setError(errJson.detail || "Failed to initialize OAuth flow.");
      }
    } catch (err: any) {
      setError(err.message || "OAuth network error.");
    } finally {
      setAuthorizing(false);
    }
  };

  const handleCompleteConnection = async () => {
    if (!authCode.trim() || !connectingPlatform) return;
    setError(null);
    try {
      const endpoint =
        connectingPlatform === "YOUTUBE"
          ? `http://localhost:8000/api/v1/social/oauth/youtube/callback?code=${encodeURIComponent(authCode)}&state=mock_state&redirect_uri=${encodeURIComponent(callbackUri)}`
          : `http://localhost:8000/api/v1/social/oauth/instagram/callback?code=${encodeURIComponent(authCode)}&state=mock_state&redirect_uri=${encodeURIComponent(callbackUri)}`;

      const res = await fetch(endpoint, {
        headers: { Authorization: "Bearer dev_token_owner_1" },
      });
      if (res.ok) {
        setSuccessMsg(`Successfully connected ${connectingPlatform} account!`);
        setConnectingPlatform(null);
        setAuthCode("");
        fetchAccounts();
      } else {
        const errJson = await res.json();
        setError(errJson.detail || "Authorization code exchange failed.");
      }
    } catch (err: any) {
      setError(err.message || "Connection exchange error.");
    }
  };

  const handleHealthCheck = async (accountId: string) => {
    setError(null);
    try {
      const res = await fetch(`http://localhost:8000/api/v1/social/accounts/${accountId}/health`, {
        method: "POST",
        headers: { Authorization: "Bearer dev_token_owner_1" },
      });
      if (res.ok) {
        setSuccessMsg("Account connection health verified.");
        fetchAccounts();
      } else {
        const errJson = await res.json();
        setError(errJson.detail || "Health check failed.");
      }
    } catch (err: any) {
      setError(err.message || "Health check request failed.");
    }
  };

  const handleDisconnect = async (accountId: string) => {
    if (!confirm("Are you sure you want to disconnect this social account?")) return;
    try {
      const res = await fetch(`http://localhost:8000/api/v1/social/accounts/${accountId}/disconnect`, {
        method: "POST",
        headers: { Authorization: "Bearer dev_token_owner_1" },
      });
      if (res.ok) {
        setSuccessMsg("Account disconnected.");
        fetchAccounts();
      }
    } catch (err: any) {
      setError("Failed to disconnect account.");
    }
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      {/* Top Banner */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-surface-850 p-6 rounded-xl border border-surface-800">
        <div>
          <div className="flex items-center gap-2">
            <Share2 className="w-5 h-5 text-brand-500" />
            <h2 className="text-lg font-bold text-white">Social Platform Integration</h2>
          </div>
          <p className="text-xs text-gray-400 mt-1">
            Connect authentic YouTube Data API and Meta Graph API credentials. Tokens are encrypted at rest using AES-256-GCM.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => handleStartOAuth("YOUTUBE")}
            className="flex items-center gap-2 px-3 py-2 bg-red-600/20 hover:bg-red-600/30 text-red-400 border border-red-500/30 rounded-lg text-xs font-semibold transition-all"
          >
            <Youtube className="w-4 h-4" />
            Connect YouTube
          </button>
          <button
            onClick={() => handleStartOAuth("INSTAGRAM")}
            className="flex items-center gap-2 px-3 py-2 bg-pink-600/20 hover:bg-pink-600/30 text-pink-400 border border-pink-500/30 rounded-lg text-xs font-semibold transition-all"
          >
            <Instagram className="w-4 h-4" />
            Connect Instagram
          </button>
        </div>
      </div>

      {/* Notifications */}
      {error && (
        <div className="p-4 bg-red-500/10 border border-red-500/30 rounded-xl flex items-center gap-3 text-red-400 text-xs">
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {successMsg && (
        <div className="p-4 bg-green-500/10 border border-green-500/30 rounded-xl flex items-center gap-3 text-green-400 text-xs">
          <CheckCircle2 className="w-4 h-4 flex-shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* API Credential Status Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-surface-850 p-4 rounded-xl border border-surface-800 flex items-start gap-3">
          <div className="p-2.5 bg-red-500/10 rounded-lg border border-red-500/20 text-red-400">
            <Youtube className="w-5 h-5" />
          </div>
          <div className="flex-1">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-white">YouTube Data API v3</span>
              {configStatus?.youtube?.configured ? (
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-green-500/20 text-green-400 border border-green-500/30 font-semibold">
                  API Configured
                </span>
              ) : (
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-surface-750 text-gray-400 border border-surface-700 font-semibold">
                  Unconfigured in .env
                </span>
              )}
            </div>
            <p className="text-[11px] text-gray-400 mt-1">
              Supports resumable upload chunking, synthetic media labels, and anti-duplicate reconciliation.
            </p>
          </div>
        </div>

        <div className="bg-surface-850 p-4 rounded-xl border border-surface-800 flex items-start gap-3">
          <div className="p-2.5 bg-pink-500/10 rounded-lg border border-pink-500/20 text-pink-400">
            <Instagram className="w-5 h-5" />
          </div>
          <div className="flex-1">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-white">Meta Graph API v19.0 (Reels)</span>
              {configStatus?.instagram?.configured ? (
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-green-500/20 text-green-400 border border-green-500/30 font-semibold">
                  API Configured
                </span>
              ) : (
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-surface-750 text-gray-400 border border-surface-700 font-semibold">
                  Unconfigured in .env
                </span>
              )}
            </div>
            <p className="text-[11px] text-gray-400 mt-1">
              Requires Instagram Professional (Creator / Business) account linked to a Facebook Page.
            </p>
          </div>
        </div>
      </div>

      {/* Connected Accounts List */}
      <div className="bg-surface-850 rounded-xl border border-surface-800 overflow-hidden">
        <div className="px-6 py-4 border-b border-surface-800 flex items-center justify-between">
          <h3 className="text-xs font-bold text-white uppercase tracking-wider">
            Connected Accounts ({accounts.length})
          </h3>
          <button
            onClick={fetchAccounts}
            className="text-gray-400 hover:text-gray-200 transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>

        {loading ? (
          <div className="p-8 text-center text-xs text-gray-400">Loading connected accounts...</div>
        ) : accounts.length === 0 ? (
          <div className="p-12 text-center">
            <ShieldCheck className="w-8 h-8 text-gray-600 mx-auto mb-2" />
            <p className="text-xs font-semibold text-gray-300">No social accounts connected yet</p>
            <p className="text-[11px] text-gray-500 mt-1 max-w-sm mx-auto">
              Connect your YouTube channel or Instagram Creator account to publish directly from the Approval Center.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-surface-800">
            {accounts.map((acc) => (
              <div key={acc.id} className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <div
                    className={`p-2.5 rounded-xl ${
                      acc.platform === "YOUTUBE"
                        ? "bg-red-500/10 text-red-400 border border-red-500/20"
                        : "bg-pink-500/10 text-pink-400 border border-pink-500/20"
                    }`}
                  >
                    {acc.platform === "YOUTUBE" ? (
                      <Youtube className="w-6 h-6" />
                    ) : (
                      <Instagram className="w-6 h-6" />
                    )}
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-bold text-white">{acc.account_name}</span>
                      <span className="text-xs text-gray-400">{acc.account_handle}</span>
                      <span
                        className={`text-[9px] px-1.5 py-0.5 rounded font-semibold uppercase ${
                          acc.status === "CONNECTED"
                            ? "bg-green-500/20 text-green-400 border border-green-500/30"
                            : "bg-amber-500/20 text-amber-400 border border-amber-500/30"
                        }`}
                      >
                        {acc.status}
                      </span>
                    </div>
                    <div className="flex items-center gap-4 text-[10px] text-gray-400 mt-1.5">
                      <span className="flex items-center gap-1">
                        <KeyRound className="w-3 h-3 text-gray-500" />
                        AES-256-GCM Encrypted
                      </span>
                      {acc.token_expires_at && (
                        <span className="flex items-center gap-1">
                          <Clock className="w-3 h-3 text-gray-500" />
                          Expires: {new Date(acc.token_expires_at).toLocaleDateString()}
                        </span>
                      )}
                      <span className="text-gray-500">ID: {acc.account_id}</span>
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleHealthCheck(acc.id)}
                    className="flex items-center gap-1.5 px-3 py-1.5 bg-surface-750 hover:bg-surface-700 text-gray-200 border border-surface-700 rounded-lg text-xs transition-colors"
                  >
                    <RefreshCw className="w-3.5 h-3.5 text-gray-400" />
                    Health Check
                  </button>
                  <button
                    onClick={() => handleDisconnect(acc.id)}
                    className="p-1.5 hover:bg-red-500/10 text-gray-500 hover:text-red-400 rounded-lg transition-colors"
                    title="Disconnect Account"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Connect Modal */}
      {connectingPlatform && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-surface-850 border border-surface-750 rounded-2xl p-6 max-w-lg w-full space-y-4 shadow-2xl">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                {connectingPlatform === "YOUTUBE" ? (
                  <Youtube className="w-5 h-5 text-red-500" />
                ) : (
                  <Instagram className="w-5 h-5 text-pink-500" />
                )}
                <h3 className="text-sm font-bold text-white">
                  Connect {connectingPlatform === "YOUTUBE" ? "YouTube Channel" : "Instagram Account"}
                </h3>
              </div>
              <button
                onClick={() => setConnectingPlatform(null)}
                className="text-gray-400 hover:text-white text-xs font-bold"
              >
                ✕
              </button>
            </div>

            <p className="text-xs text-gray-400">
              Complete authorization via the platform OAuth consent screen. Copy and paste the resulting authorization code below.
            </p>

            <div className="space-y-3">
              <div>
                <label className="text-[11px] font-semibold text-gray-300 block mb-1">
                  OAuth Authorization Code
                </label>
                <input
                  type="text"
                  value={authCode}
                  onChange={(e) => setAuthCode(e.target.value)}
                  placeholder="Paste 4/0A... or auth code from URL"
                  className="w-full bg-surface-900 border border-surface-700 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-brand-500"
                />
              </div>

              <div>
                <label className="text-[11px] font-semibold text-gray-300 block mb-1">
                  Redirect URI
                </label>
                <input
                  type="text"
                  value={callbackUri}
                  onChange={(e) => setCallbackUri(e.target.value)}
                  className="w-full bg-surface-900 border border-surface-700 rounded-lg px-3 py-2 text-xs text-gray-400"
                />
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                onClick={() => setConnectingPlatform(null)}
                className="px-3 py-2 rounded-lg text-xs font-medium text-gray-400 hover:text-white"
              >
                Cancel
              </button>
              <button
                onClick={handleCompleteConnection}
                disabled={!authCode.trim()}
                className="px-4 py-2 bg-brand-600 hover:bg-brand-500 disabled:opacity-50 text-white rounded-lg text-xs font-semibold shadow-lg shadow-brand-500/20"
              >
                Complete Connection
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
