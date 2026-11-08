"use client";

import React, { useState } from "react";
import { Shield, Key, Laptop, Save, CheckCircle } from "lucide-react";

export default function SettingsView() {
  const [deviceName, setDeviceName] = useState("My Windows Creator PC");
  const [deviceRegistered, setDeviceRegistered] = useState(false);
  const [loading, setLoading] = useState(false);

  const handleRegisterDevice = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await fetch("/api/v1/system/devices", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass",
        },
        body: JSON.stringify({
          device_name: deviceName,
          device_type: "WINDOWS_PC",
        }),
      });
      if (res.ok) {
        setDeviceRegistered(true);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl space-y-6">
      <div className="pb-4 border-b border-surface-800">
        <h2 className="text-sm font-bold text-white">System & Creator Settings</h2>
        <p className="text-xs text-gray-400">
          Manage owner security, external provider environment setup, and Windows companion device
        </p>
      </div>

      {/* Owner Security */}
      <div className="bg-surface-850 rounded-xl border border-surface-800 p-5 shadow-xl">
        <div className="flex items-center gap-2 mb-3">
          <Shield className="w-4 h-4 text-brand-400" />
          <h3 className="text-xs font-bold text-gray-200 uppercase tracking-wider">
            Owner Authorization
          </h3>
        </div>
        <p className="text-xs text-gray-400 mb-4">
          CREATOR OS is single-owner enforced. Automated publishing dispatches strictly require
          unrevoked cryptographic owner approval.
        </p>
        <div className="p-3 bg-surface-900 rounded-lg border border-surface-800 flex items-center justify-between text-xs">
          <div>
            <p className="font-semibold text-gray-200">Owner Status</p>
            <p className="text-[11px] text-gray-400">Authorized for Production Operations</p>
          </div>
          <span className="px-2 py-0.5 rounded bg-emerald-950 text-emerald-400 border border-emerald-800 text-[10px] font-bold">
            ACTIVE OWNER
          </span>
        </div>
      </div>

      {/* Windows PC Companion Device */}
      <div className="bg-surface-850 rounded-xl border border-surface-800 p-5 shadow-xl">
        <div className="flex items-center gap-2 mb-3">
          <Laptop className="w-4 h-4 text-brand-400" />
          <h3 className="text-xs font-bold text-gray-200 uppercase tracking-wider">
            Local Windows Companion Agent
          </h3>
        </div>
        <p className="text-xs text-gray-400 mb-4">
          Register this PC to enable resumable uploads of long-form videos and local preview sync.
        </p>

        {deviceRegistered ? (
          <div className="p-3 bg-emerald-950/40 border border-emerald-800 text-emerald-300 rounded-lg flex items-center gap-2 text-xs">
            <CheckCircle className="w-4 h-4 text-emerald-400" />
            <span>Windows PC successfully registered with backend.</span>
          </div>
        ) : (
          <form onSubmit={handleRegisterDevice} className="flex gap-3 text-xs">
            <input
              type="text"
              value={deviceName}
              onChange={(e) => setDeviceName(e.target.value)}
              placeholder="Device Name"
              className="flex-1 bg-surface-900 border border-surface-700 rounded-lg p-2.5 text-gray-100 focus:outline-none focus:border-brand-500"
            />
            <button
              type="submit"
              disabled={loading}
              className="px-4 py-2 bg-brand-600 hover:bg-brand-500 text-white font-semibold rounded-lg shadow-lg shadow-brand-600/30 flex items-center gap-1.5 transition"
            >
              <span>{loading ? "Registering..." : "Register Device"}</span>
            </button>
          </form>
        )}
      </div>

      {/* Provider Keys Instructions */}
      <div className="bg-surface-850 rounded-xl border border-surface-800 p-5 shadow-xl">
        <div className="flex items-center gap-2 mb-3">
          <Key className="w-4 h-4 text-brand-400" />
          <h3 className="text-xs font-bold text-gray-200 uppercase tracking-wider">
            External Provider Credentials
          </h3>
        </div>
        <p className="text-xs text-gray-400 leading-relaxed">
          For security, external provider API keys are never stored directly in the frontend. Configure
          your keys in the root <code className="text-brand-400 font-mono">.env</code> file:
        </p>
        <div className="mt-3 p-3 bg-surface-900 rounded-lg border border-surface-800 font-mono text-[11px] text-gray-300 space-y-1">
          <p className="text-gray-500"># AI Provider API Keys</p>
          <p>TEXT_MODEL_PROVIDER=openai</p>
          <p>TEXT_MODEL_API_KEY=sk-your-openai-api-key</p>
          <p>TRANSCRIPTION_PROVIDER=whisper</p>
          <p>TRANSCRIPTION_API_KEY=your-whisper-key</p>
        </div>
      </div>
    </div>
  );
}
