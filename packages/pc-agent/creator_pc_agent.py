#!/usr/bin/env python3
"""
CREATOR OS — PC Companion Agent CLI
Handles local device pairing, resumable chunked video uploads, and heartbeat reporting.
"""

import argparse
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional
import urllib.error
import urllib.parse
import urllib.request


CONFIG_FILE = Path(".creator_agent_config.json")


def load_config() -> Dict:
    if CONFIG_FILE.is_file():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_config(cfg: Dict):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def compute_sha256(file_path: Path) -> str:
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest().lower()


def http_request(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    data: Optional[bytes] = None,
) -> Dict:
    hdrs = headers or {}
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            resp_body = resp.read()
            if resp_body:
                return json.loads(resp_body.decode("utf-8"))
            return {}
    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"HTTP {e.code} Error: {err_msg}")


def register_device(server_url: str, owner_token: str, device_name: str):
    print(f"Registering PC companion '{device_name}' with {server_url}...")
    url = f"{server_url.rstrip('/')}/api/v1/devices/register"
    payload = {
        "device_name": device_name,
        "device_type": "WINDOWS_PC",
        "client_version": "1.0.0",
        "capabilities": {"local_ffmpeg": True, "resumable_upload": True}
    }
    data = json.dumps(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {owner_token}"
    }

    resp = http_request(url, method="POST", headers=headers, data=data)
    cfg = load_config()
    cfg["server_url"] = server_url
    cfg["device_id"] = resp["device_id"]
    cfg["device_name"] = resp["device_name"]
    cfg["device_token"] = resp["device_token"]
    save_config(cfg)
    print(f"[OK] Device registered successfully! Device ID: {resp['device_id']}")


def heartbeat(server_url: Optional[str] = None):
    cfg = load_config()
    server = server_url or cfg.get("server_url", "http://localhost:8000")
    device_token = cfg.get("device_token")
    if not device_token:
        print("Error: Device is not paired. Run 'register' first.")
        sys.exit(1)

    url = f"{server.rstrip('/')}/api/v1/devices/heartbeat"
    headers = {"X-Device-Token": device_token}
    resp = http_request(url, method="POST", headers=headers)
    print(f"[OK] Heartbeat acknowledged by server at {resp.get('server_time')}")


def upload_file_resumable(
    server_url: str,
    owner_token: str,
    project_id: str,
    file_path: Path,
    chunk_size_mb: int = 5,
):
    if not file_path.is_file():
        print(f"Error: File '{file_path}' does not exist.")
        sys.exit(1)

    file_size = file_path.stat().st_size
    chunk_size = chunk_size_mb * 1024 * 1024
    total_chunks = math.ceil(file_size / chunk_size)

    print(f"Calculating SHA-256 for '{file_path.name}' ({file_size / (1024*1024):.2f} MB)...")
    file_sha256 = compute_sha256(file_path)
    print(f"File SHA-256: {file_sha256}")

    # Step 1: Init Session
    init_url = f"{server_url.rstrip('/')}/api/v1/media/upload/init"
    init_payload = {
        "project_id": project_id,
        "file_name": file_path.name,
        "file_size_bytes": file_size,
        "chunk_size_bytes": chunk_size,
        "expected_sha256": file_sha256,
        "mime_type": "video/mp4"
    }
    init_resp = http_request(
        init_url,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {owner_token}"
        },
        data=json.dumps(init_payload).encode("utf-8"),
    )
    session_id = init_resp["session_id"]
    print(f"[OK] Upload session initialized: {session_id} ({total_chunks} chunks)")

    # Step 2: Check status for resumption
    status_url = f"{server_url.rstrip('/')}/api/v1/media/upload/status/{session_id}"
    status_resp = http_request(
        status_url,
        method="GET",
        headers={"Authorization": f"Bearer {owner_token}"}
    )
    missing_chunks = set(status_resp["missing_chunks"])
    print(f"Pending chunks to upload: {len(missing_chunks)}/{total_chunks}")

    # Step 3: Upload each chunk
    chunk_url = f"{server_url.rstrip('/')}/api/v1/media/upload/chunk"
    with open(file_path, "rb") as f:
        for index in range(total_chunks):
            offset = index * chunk_size
            f.seek(offset)
            chunk_data = f.read(chunk_size)

            if index not in missing_chunks:
                continue

            chunk_sha = hashlib.sha256(chunk_data).hexdigest()

            # Construct multipart form body manually without external dependencies
            boundary = f"----WebKitFormBoundary{secrets.token_hex(16)}"
            body = bytearray()

            def add_field(name: str, val: str):
                body.extend(f"--{boundary}\r\n".encode("utf-8"))
                body.extend(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
                body.extend(f"{val}\r\n".encode("utf-8"))

            add_field("session_id", session_id)
            add_field("chunk_index", str(index))
            add_field("offset_bytes", str(offset))
            add_field("chunk_sha256", chunk_sha)

            body.extend(f"--{boundary}\r\n".encode("utf-8"))
            body.extend(
                f'Content-Disposition: form-data; name="chunk_file"; filename="chunk_{index}.part"\r\n'.encode("utf-8")
            )
            body.extend(b"Content-Type: application/octet-stream\r\n\r\n")
            body.extend(chunk_data)
            body.extend(b"\r\n")
            body.extend(f"--{boundary}--\r\n".encode("utf-8"))

            headers = {
                "Content-Type": f"multipart/form-data; boundary={boundary}",
                "Authorization": f"Bearer {owner_token}"
            }

            max_retries = 3
            for attempt in range(max_retries):
                try:
                    http_request(chunk_url, method="POST", headers=headers, data=bytes(body))
                    pct = round(((total_chunks - len(missing_chunks) + 1) / total_chunks) * 100, 1)
                    print(f"-> Uploaded chunk {index + 1}/{total_chunks} ({pct}%)")
                    missing_chunks.discard(index)
                    break
                except Exception as e:
                    if attempt == max_retries - 1:
                        raise e
                    time.sleep(1 * (attempt + 1))

    # Step 4: Complete Session
    print("All chunks uploaded. Finalizing assembly and metadata verification on server...")
    complete_url = f"{server_url.rstrip('/')}/api/v1/media/upload/complete/{session_id}"
    comp_resp = http_request(
        complete_url,
        method="POST",
        headers={"Authorization": f"Bearer {owner_token}"}
    )
    print(f"\n=== UPLOAD COMPLETED SUCCESSFULLY ===")
    print(f"Media ID:        {comp_resp.get('id')}")
    print(f"File Name:       {comp_resp.get('file_name')}")
    print(f"Duration:        {comp_resp.get('duration_seconds')}s")
    print(f"Resolution:      {comp_resp.get('width')}x{comp_resp.get('height')} ({comp_resp.get('aspect_ratio')})")
    print(f"FPS:             {comp_resp.get('frame_rate')}")
    print(f"Video Codec:     {comp_resp.get('video_codec')}")
    print(f"Audio Codec:     {comp_resp.get('audio_codec')}")
    print(f"Storage Path:    {comp_resp.get('storage_path')}")


def main():
    import secrets  # used in multipart boundary
    parser = argparse.ArgumentParser(description="CREATOR OS PC Companion Agent")
    subparsers = parser.add_subparsers(dest="command")

    reg_p = subparsers.add_parser("register", help="Pair device with CREATOR OS server")
    reg_p.add_argument("--server", default="http://localhost:8000", help="Server API base URL")
    reg_p.add_argument("--token", required=True, help="Owner session token")
    reg_p.add_argument("--device-name", default="Windows Workstation", help="Device name")

    hb_p = subparsers.add_parser("heartbeat", help="Send heartbeat")
    hb_p.add_argument("--server", help="Server API base URL")

    up_p = subparsers.add_parser("upload", help="Upload video file resumably")
    up_p.add_argument("--server", default="http://localhost:8000", help="Server API base URL")
    up_p.add_argument("--token", required=True, help="Owner session token")
    up_p.add_argument("--project-id", required=True, help="Project ID")
    up_p.add_argument("--file", required=True, help="Path to video file")
    up_p.add_argument("--chunk-size-mb", type=int, default=5, help="Chunk size in MB")

    args = parser.parse_args()

    if args.command == "register":
        register_device(args.server, args.token, args.device_name)
    elif args.command == "heartbeat":
        heartbeat(args.server)
    elif args.command == "upload":
        upload_file_resumable(
            args.server,
            args.token,
            args.project_id,
            Path(args.file),
            chunk_size_mb=args.chunk_size_mb
        )
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
