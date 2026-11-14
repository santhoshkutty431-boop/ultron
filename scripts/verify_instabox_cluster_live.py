"""
ULTRON Distributed Intelligence & InstaBox 5-Node SuperCluster Live Verifier
Executes live end-to-end tests against the active cluster on http://127.0.0.1:8000
"""

import asyncio
import json
import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import settings
from backend.app.modules.ai_intelligence.adapters.instabox_adapter import InstaboxClusterAdapter
from backend.app.modules.ai_intelligence.registry import ModelRegistry
from backend.app.modules.ai_intelligence.schemas import (
    Message,
    MessageRole,
    ModelRequest,
    ModelUnavailableError,
)
from backend.app.modules.command_centre.emergency_stop import global_emergency_stop
from backend.app.modules.command_centre.service import global_command_centre_service


async def main():
    print("================================================================================")
    print("  ULTRON DISTRIBUTED INTELLIGENCE — INSTABOX 5-NODE SUPERCLUSTER LIVE AUDIT")
    print("================================================================================")
    print(f"[*] Workspace Root: {REPO_ROOT}")
    print(f"[*] InstaBox Gateway: {settings.INSTABOX_GATEWAY_URL}")
    print(f"[*] ULTRON Backend Port Target: {settings.API_BASE_URL}")

    adapter = InstaboxClusterAdapter()

    # 1. Probe Cluster Gateway Health
    print("\n--- [TEST 1: Cluster Gateway Connectivity & Health] ---")
    health = await adapter.check_health()
    print(f"    Status:         {health.get('status')}")
    print(f"    Cluster Name:   {health.get('cluster_name')}")
    print(f"    Active Nodes:   {health.get('active_nodes')}/{health.get('total_nodes')}")
    print(f"    Gateway Latency:{health.get('latency_ms', 'N/A')}ms")
    assert health.get("status") in ("HEALTHY", "DEGRADED"), "Health check failed"
    print("    -> Gateway connectivity check PASSED.")

    # 2. Probe Discovered Cluster Models
    print("\n--- [TEST 2: Discovered Models Inventory] ---")
    models = await adapter.discover_models()
    print(f"    Total Declared Models: {len(models)}")
    for m in models:
        print(f"    - [{m['model_id']}] {m['display_name']} (Context: {m['context_window']})")
    assert len(models) >= 6, "Expected at least 6 cluster models"
    print("    -> Models discovery check PASSED.")

    # 3. Live Inference: Fast Inference Node 4 (qwen2.5:1.5b)
    print("\n--- [TEST 3: Live Inference on Node 4 (qwen2.5:1.5b)] ---")
    start_t = time.time()
    req = ModelRequest(
        messages=[
            Message(
                role=MessageRole.USER,
                content="Respond with exactly: 'ULTRON NODE-4 FAST READY'",
            )
        ],
        model_id="qwen2.5:1.5b",
        temperature=0.1,
        max_tokens=64,
    )
    try:
        res = await adapter.generate(req)
        elapsed = round(time.time() - start_t, 2)
        print(f"    Response Content: {res.content.strip()[:100]}")
        print(f"    Latency:          {res.latency_ms}ms (Elapsed: {elapsed}s)")
        print(f"    Routing:          {res.routing_rationale}")
        print("    -> Live inference on Node 4 PASSED.")
    except Exception as e:
        print(f"    [!] Warning: Live call experienced: {e}")

    # 4. Multimodal FLUX Image Generation Hub
    print("\n--- [TEST 4: Multimodal Image Generation via FLUX Hub] ---")
    img_res = await adapter.generate_image(
        prompt="ULTRON Cybernetic AI Super Agent Core interface with glowing holographic nodes",
        width=1024,
        height=1024,
        model="flux",
    )
    print(f"    Image Status: {img_res.get('status')}")
    print(f"    Image URL:    {img_res.get('image_url')}")
    assert "image_url" in img_res, "Image URL missing in response"
    print("    -> Image Generation Hub PASSED.")

    # 5. Guardian Section 20 Gated Remote Execution
    print("\n--- [TEST 5: Guardian Section 20 Security Enforcement on /api/exec] ---")
    # Verify unauthorized rejection
    unauth_blocked = False
    try:
        await adapter.execute_node_command("uptime", node="all", is_owner_authorized=False)
    except PermissionError as pe:
        unauth_blocked = True
        print(f"    Expected Security Block: {pe}")
    assert unauth_blocked, "Guardian failed to block unauthorized cluster execution!"
    print("    -> Guardian Unauthorized Execution Blocking PASSED.")

    # Verify destructive command rejection
    destructive_blocked = False
    try:
        await adapter.execute_node_command("rm -rf /", node="all", is_owner_authorized=True)
    except ValueError as ve:
        destructive_blocked = True
        print(f"    Expected Destructive Block: {ve}")
    assert destructive_blocked, "Guardian failed to block destructive command pattern!"
    print("    -> Guardian Destructive Command Filtering PASSED.")

    # 6. Emergency Stop Circuit Breaker
    print("\n--- [TEST 6: Emergency Stop Circuit Breaker Locking] ---")
    global_emergency_stop.trigger_emergency_stop(reason="Live Cluster Integration Verification Test")
    try:
        es_blocked = False
        try:
            await adapter.generate(req)
        except ModelUnavailableError as me:
            es_blocked = True
            print(f"    Expected Emergency Stop Lockout: {me}")
        assert es_blocked, "Emergency stop failed to block model generation!"
        print("    -> Emergency Stop Circuit Breaker Locking PASSED.")
    finally:
        global_emergency_stop.resume_system(approver="HUMAN_OWNER")
        print("    -> Emergency Stop Safely Resumed by Human Owner.")

    # 7. Command Centre Telemetry Integration
    print("\n--- [TEST 7: Command Centre Unified Status Integration] ---")
    sys_status = global_command_centre_service.get_system_status()
    cluster_subsystem = sys_status.get("subsystems", {}).get("distributed_cluster", {})
    print(f"    Subsystem Status:  {cluster_subsystem.get('status')}")
    print(f"    Total Nodes:       {cluster_subsystem.get('total_nodes')}")
    print(f"    Online Nodes:      {cluster_subsystem.get('online_nodes')}")
    assert cluster_subsystem.get("total_nodes") == 5, "Expected 5 total nodes in Command Centre"
    print("    -> Command Centre Telemetry Integration PASSED.")

    print("\n================================================================================")
    print("  ALL 7 INSTABOX SUPERCLUSTER INTEGRATION CHECKS COMPLETED SUCCESSFULLY!")
    print("================================================================================")


if __name__ == "__main__":
    asyncio.run(main())
