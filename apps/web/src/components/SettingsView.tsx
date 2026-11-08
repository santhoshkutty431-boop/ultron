"use client";

import React, { useState, useEffect } from "react";
import { Shield, Key, Laptop, Save, CheckCircle, Trash2, RefreshCw, AlertCircle } from "lucide-react";

interface DeviceItem {
  id: string;
  device_name: string;
  device_type: string;
  client_version: string;
  is_revoked: boolean;
  last_heartbeat: string | null;
  created_at: string;
}

export default function SettingsView() {
  const [deviceName, setDeviceName] = useState("Studio Windows Workstation");
  const [devices, setDevices] = useState<DeviceItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [newDeviceToken, setNewDeviceToken] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  useEffect(() => {
    fetchDevices();
  }, []);

  const fetchDevices = async () => {
    try {
      const res = await fetch("/api/v1/devices", {
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (res.ok) {
        const data = await res.json();
        setDevices(data);
      }
    } catch (e) {
      console.warn("Could not fetch devices:", e);
    }
  };

  const handleRegisterDevice = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setActionMsg(null);
    try {
      const res = await fetch("/api/v1/devices/register", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Token": "dev_session_token_bypass",
        },
        body: JSON.stringify({
          device_name: deviceName,
          device_type: "WINDOWS_PC",
          client_version: "1.0.0",
          capabilities: { local_ffmpeg: true, resumable_upload: true },
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setNewDeviceToken(data.device_token);
        setActionMsg(`Device '${data.device_name}' paired successfully!`);
        fetchDevices();
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  const handleRevokeDevice = async (deviceId: string) => {
    try {
      const res = await fetch(`/api/v1/devices/${deviceId}/revoke`, {
        method: "POST",
        headers: { "X-Session-Token": "dev_session_token_bypass" },
      });
      if (res.ok) {
        fetchDevices();
      }
    } catch (e) {
      console.error(e);
    }
  };

  return (
    <div className="max-w-4xl space-y-6">
      <div className="pb-4 border-b border-surface-800">
        <h2 className="text-sm font-bold text-white">System & Creator Settings</h2>
        <p className="text-xs text-gray-400">
          Manage owner security, external provider environment setup, and Windows companion devices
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

      {/* Windows PC Companion Devices */}
      <div className="bg-surface-850 rounded-xl border border-surface-800 p-5 shadow-xl space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Laptop className="w-4 h-4 text-brand-400" />
            <h3 className="text-xs font-bold text-gray-200 uppercase tracking-wider">
              Local Windows Companion Agents
            </h3>
          </div>
          <button
            onClick={fetchDevices}
            className="text-xs text-surface-400 hover:text-white flex items-center gap-1"
          >
            <RefreshCw className="w-3 h-3" /> Refresh
          </button>
        </div>
        <p className="text-xs text-gray-400">
          Register Windows PC workstations to enable resumable uploads of raw footage, local FFmpeg workloads, and automatic heartbeat sync.
        </p>

        {actionMsg && (
          <div className="p-3 bg-emerald-950/40 border border-emerald-800 text-emerald-300 rounded-lg flex items-center gap-2 text-xs">
            <CheckCircle className="w-4 h-4 text-emerald-400 shrink-0" />
            <span>{actionMsg}</span>
          </div>
        )}

        {newDeviceToken && (
          <div className="p-3 bg-brand-950/40 border border-brand-800 rounded-lg text-xs space-y-1">
            <span className="text-brand-300 font-bold block">One-Time Device Pairing Secret:</span>
            <code className="text-[11px] text-brand-200 font-mono break-all block bg-surface-900 p-2 rounded">
              {newDeviceToken}
            </code>
            <p className="text-[10px] text-surface-400">
              Save this token to your local companion script or <code className="text-brand-400">.creator_agent_config.json</code>.
            </p>
          </div>
        )}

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
            <span>{loading ? "Registering..." : "Pair New Device"}</span>
          </button>
        </form>

        {/* Registered Devices List */}
        <div className="pt-2">
          <h4 className="text-xs font-semibold text-surface-400 uppercase tracking-wider mb-2">
            Paired Devices ({devices.length})
          </h4>
          {devices.length === 0 ? (
            <p className="text-xs text-surface-500">No companion devices paired yet.</p>
          ) : (
            <div className="space-y-2">
              {devices.map((d) => (
                <div
                  key={d.id}
                  className="p-3 bg-surface-900 rounded-lg border border-surface-800 flex items-center justify-between text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-white">{d.device_name}</span>
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-surface-800 text-surface-400">
                        {d.device_type} (v{d.client_version})
                      </span>
                      {d.is_revoked ? (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-red-950 text-red-400 border border-red-800">
                          REVOKED
                        </span>
                      ) : (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-400 border border-emerald-800">
                          PAIRED
                        </span>
                      )}
                    </div>
                    <p className="text-[10px] text-surface-400 mt-1">
                      Last Heartbeat: {d.last_heartbeat ? new Date(d.last_heartbeat).toLocaleString() : "Never"}
                    </p>
                  </div>

                  {!d.is_revoked && (
                    <button
                      onClick={() => handleRevokeDevice(d.id)}
                      className="text-xs text-red-400 hover:text-red-300 flex items-center gap-1 px-2.5 py-1 rounded bg-red-500/10 border border-red-500/20"
                    >
                      <Trash2 className="w-3 h-3" /> Revoke
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
