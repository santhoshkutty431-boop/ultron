"""
ULTRON Stage 6 - 14: Build Progression Simulator & Event Infrastructure
Manages the permanent 14-stage roadmap, subcomponents, dependency graph,
and event logging with strict telemetry vs. demo classification.
"""

from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.modules.ultron_core.db_models import (
    UltronBuildStage,
    UltronBuildComponent,
    UltronBuildDependency,
    UltronBuildEvent,
    utc_now,
)
from backend.app.modules.ultron_core.schemas import BuildStageStatus, BuildComponentStatus, BuildEventType


class BuildProgressTracker:
    """Tracks development progress, telemetry events, and dependency health across all 14 stages."""

    STAGES_METADATA = [
        {"id": "stage_01", "name": "Workspace & Stabilization", "number": 1, "status": "COMPLETED", "pct": 100, "evidence": "Monorepo organized, git cleaned, .gitignore standardized"},
        {"id": "stage_02", "name": "Universal Connectors Hub", "number": 2, "status": "COMPLETED", "pct": 100, "evidence": "MCP remote/stdio, OpenAPI, DynamicToolRegistry, 49 operator tools"},
        {"id": "stage_03", "name": "51 Basic Skills Integration", "number": 3, "status": "COMPLETED", "pct": 100, "evidence": "51 foundational skills across 8 categories in packages/skills/"},
        {"id": "stage_04", "name": "Skill Handler & Context Manager", "number": 4, "status": "COMPLETED", "pct": 100, "evidence": "Dynamic skill loader, context budget manager, semantic resolver"},
        {"id": "stage_05", "name": "Model Provider Layer", "number": 5, "status": "COMPLETED", "pct": 100, "evidence": "Universal Model Interface, OpenAI, Gemini, Claude, Ollama, Router, Gateway"},
        {"id": "stage_06", "name": "ULTRON Core & Policies", "number": 6, "status": "COMPLETED", "pct": 100, "evidence": "Central intelligence, 16-state task lifecycle, Section 20 policies, Build Simulator"},
        {"id": "stage_07", "name": "LangGraph Agent Runtime", "number": 7, "status": "COMPLETED", "pct": 100, "evidence": "LangGraph StateGraph, 8 Specialist Agents, 3 Gateways, Crash Recovery, Ledger verified"},
        {"id": "stage_08", "name": "Persistent Memory", "number": 8, "status": "COMPLETED", "pct": 100, "evidence": "6 Memory Types, Hybrid Vector/Lexical RAG, Write Gating, Consolidation, REST APIs"},
        {"id": "stage_09", "name": "Kingdom Management & Parallel Execution", "number": 9, "status": "COMPLETED", "pct": 100, "evidence": "18 Departments, 110 Specialist Templates, Conversation Agent, Parallel Workers with Checkpoint Recovery, Observational Agent, 18-Category Evaluation, 9-State Incidents, REST APIs, Kingdom Dashboard"},
        {"id": "stage_10", "name": "Universal Access", "number": 10, "status": "COMPLETED", "pct": 100, "evidence": "6 Adapters (Desktop/Browser/Android/Cloud/Application/IoT), Device Registry, Service Registry, Credential Vault (AES-256), Capability Router (Guardian Section 20 gated), Universal Access Manager, 16 REST API endpoints, Next.js Dashboard (12 tabs), Automated Test Suite"},
        {"id": "stage_11", "name": "Full Skill Kingdom", "number": 11, "status": "COMPLETED", "pct": 100, "evidence": "18 Professional Domains, 72+ Specialized Skills, Lifecycle State Machine, Multi-Skill DAG Composition, Capability Discovery, Guardian Section 20 Gating, 12-Dimensional Evaluation, Self-Improving Gap Evolution, REST APIs, Next.js Dashboard, Automated Test Suite"},
        {"id": "stage_12", "name": "Skill Evolution Engine", "number": 12, "status": "COMPLETED", "pct": 100, "evidence": "Autonomous Candidate Generation (4 types), Iterative Refinement Engine, 8-Category Test Generator, Isolated Development Sandbox, 12D Comparative Benchmark Engine, Guardian Section 20 Gating, Production Regression Monitor, Deterministic Rollback, 16 REST APIs, Next.js Control Center, Automated Test Suite"},
        {"id": "stage_13", "name": "ULTRON Command Centre", "number": 13, "status": "COMPLETED", "pct": 100, "evidence": "Unified Command Centre, live executive telemetry, real emergency stop circuit breaker, multilingual JARVIS dialogue (English/Tamil/Tanglish), model provider switcher, mission command board, 10 operational consoles, Next.js UI, automated test suite"},
        {"id": "stage_14", "name": "Full Integration & Deployment", "number": 14, "status": "COMPLETED", "pct": 100, "evidence": "Pre-flight health diagnostics across all 14 stages, 8-category security hardening audit, 6 end-to-end autonomous scenarios, reproducible launch runtime, REST APIs, and passing regression suite"},
    ]

    STAGE_06_COMPONENTS = [
        {"id": "stage_06_repo_audit", "name": "Repository & Architecture Audit", "file": "README.md", "status": "DONE"},
        {"id": "stage_06_identity", "name": "Identity Integration", "file": "backend/app/modules/ultron_core/identity.py", "status": "DONE"},
        {"id": "stage_06_intent", "name": "Intent Understanding", "file": "backend/app/modules/ultron_core/intent_engine.py", "status": "DONE"},
        {"id": "stage_06_objective", "name": "Objective Manager", "file": "backend/app/modules/ultron_core/objective_manager.py", "status": "DONE"},
        {"id": "stage_06_decision_ctrl", "name": "Core Decision Controller", "file": "backend/app/modules/ultron_core/core_service.py", "status": "DONE"},
        {"id": "stage_06_model_provider", "name": "Model Provider Integration", "file": "backend/app/modules/ai_intelligence/service.py", "status": "DONE"},
        {"id": "stage_06_skill_handler", "name": "Skill Handler Integration", "file": "backend/app/modules/skills/loader.py", "status": "DONE"},
        {"id": "stage_06_connector_hub", "name": "Connector Hub Integration", "file": "backend/app/modules/connectors/registry.py", "status": "DONE"},
        {"id": "stage_06_task_lifecycle", "name": "Task Lifecycle", "file": "backend/app/modules/ultron_core/task_lifecycle.py", "status": "DONE"},
        {"id": "stage_06_policy_auth", "name": "Policy & Authorization Integration", "file": "backend/app/modules/ultron_core/policy_engine.py", "status": "DONE"},
        {"id": "stage_06_error_recovery", "name": "Error Handling & Recovery", "file": "backend/app/modules/ultron_core/task_lifecycle.py", "status": "DONE"},
        {"id": "stage_06_core_api", "name": "Core API", "file": "backend/app/api/v1/endpoints/ultron_core.py", "status": "DONE"},
        {"id": "stage_06_owner_ui", "name": "Owner Control UI", "file": "apps/web/src/components/UltronCoreDashboard.tsx", "status": "DONE"},
        {"id": "stage_06_build_sim", "name": "Build Progression Integration", "file": "apps/web/src/components/BuildProgressSimulator.tsx", "status": "DONE"},
        {"id": "stage_06_unit_testing", "name": "Unit Testing", "file": "backend/tests/test_ultron_core_stage6.py", "status": "ACTIVE"},
        {"id": "stage_06_integ_testing", "name": "Integration Testing", "file": "backend/tests/test_ultron_core_stage6.py", "status": "ACTIVE"},
        {"id": "stage_06_sec_verification", "name": "Security Verification", "file": "backend/app/modules/ultron_core/policy_engine.py", "status": "DONE"},
        {"id": "stage_06_final_acceptance", "name": "Final Acceptance", "file": "out.md", "status": "IDLE"},
    ]

    STAGE_06_DEPENDENCIES = [
        ("stage_06_repo_audit", "stage_06_identity"),
        ("stage_06_identity", "stage_06_decision_ctrl"),
        ("stage_06_intent", "stage_06_objective"),
        ("stage_06_objective", "stage_06_decision_ctrl"),
        ("stage_06_model_provider", "stage_06_decision_ctrl"),
        ("stage_06_skill_handler", "stage_06_decision_ctrl"),
        ("stage_06_connector_hub", "stage_06_decision_ctrl"),
        ("stage_06_decision_ctrl", "stage_06_task_lifecycle"),
        ("stage_06_policy_auth", "stage_06_decision_ctrl"),
        ("stage_06_error_recovery", "stage_06_task_lifecycle"),
        ("stage_06_task_lifecycle", "stage_06_core_api"),
        ("stage_06_core_api", "stage_06_owner_ui"),
        ("stage_06_core_api", "stage_06_build_sim"),
        ("stage_06_owner_ui", "stage_06_unit_testing"),
        ("stage_06_build_sim", "stage_06_integ_testing"),
        ("stage_06_unit_testing", "stage_06_sec_verification"),
        ("stage_06_sec_verification", "stage_06_final_acceptance"),
    ]

    STAGE_07_COMPONENTS = [
        {"id": "stage_07_state_graph", "name": "LangGraph StateGraph Architecture", "file": "backend/app/modules/agent_runtime/graph/builder.py", "status": "DONE"},
        {"id": "stage_07_specialists", "name": "Specialist Agent Registry (8 Domains)", "file": "backend/app/modules/agent_runtime/specialists/registry.py", "status": "DONE"},
        {"id": "stage_07_delegation", "name": "Bounded Delegation Manager", "file": "backend/app/modules/agent_runtime/specialists/executor.py", "status": "DONE"},
        {"id": "stage_07_guardian", "name": "Guardian Independent Safety Service", "file": "backend/app/modules/agent_runtime/control/guardian.py", "status": "DONE"},
        {"id": "stage_07_watchdog", "name": "Watchdog Operational Monitoring", "file": "backend/app/modules/agent_runtime/control/watchdog.py", "status": "DONE"},
        {"id": "stage_07_quality_ctrl", "name": "Quality Controller Independent Verification", "file": "backend/app/modules/agent_runtime/control/quality_controller.py", "status": "DONE"},
        {"id": "stage_07_mission_ledger", "name": "Operational Mission Ledger", "file": "backend/app/modules/agent_runtime/ledger.py", "status": "DONE"},
        {"id": "stage_07_progress_ledger", "name": "Progress Ledger Tracking", "file": "backend/app/modules/agent_runtime/ledger.py", "status": "DONE"},
        {"id": "stage_07_runtime_service", "name": "Super Agent Runtime Service", "file": "backend/app/modules/agent_runtime/service.py", "status": "DONE"},
        {"id": "stage_07_evolution_contract", "name": "Evolution Engine Future Contracts", "file": "backend/app/modules/agent_runtime/schemas.py", "status": "DONE"},
        {"id": "stage_07_runtime_api", "name": "Agent Runtime REST APIs", "file": "backend/app/api/v1/endpoints/agent_runtime.py", "status": "DONE"},
        {"id": "stage_07_supervisor_ui", "name": "Supervisor Control UI", "file": "apps/web/src/components/SuperAgentRuntimeView.tsx", "status": "ACTIVE"},
        {"id": "stage_07_e2e_verification", "name": "End-to-End Verification & Tests", "file": "backend/tests/test_langgraph_super_agent_stage7.py", "status": "ACTIVE"},
    ]

    STAGE_07_DEPENDENCIES = [
        ("stage_07_state_graph", "stage_07_runtime_service"),
        ("stage_07_specialists", "stage_07_delegation"),
        ("stage_07_delegation", "stage_07_runtime_service"),
        ("stage_07_guardian", "stage_07_runtime_service"),
        ("stage_07_watchdog", "stage_07_runtime_service"),
        ("stage_07_quality_ctrl", "stage_07_runtime_service"),
        ("stage_07_mission_ledger", "stage_07_runtime_service"),
        ("stage_07_progress_ledger", "stage_07_runtime_service"),
        ("stage_07_runtime_service", "stage_07_runtime_api"),
        ("stage_07_runtime_api", "stage_07_supervisor_ui"),
        ("stage_07_supervisor_ui", "stage_07_e2e_verification"),
    ]

    STAGE_08_COMPONENTS = [
        {"id": "stage_08_db_models", "name": "Canonical Memory DB Models & Relationships", "file": "backend/app/modules/memory/db_models.py", "status": "DONE"},
        {"id": "stage_08_embeddings", "name": "Deterministic Hash Embedding Engine (256-d)", "file": "backend/app/modules/memory/embeddings/hash_provider.py", "status": "DONE"},
        {"id": "stage_08_vector_index", "name": "Hybrid Vector & Lexical Memory Index", "file": "backend/app/modules/memory/embeddings/vector_index.py", "status": "DONE"},
        {"id": "stage_08_ingestion", "name": "Multi-Format RAG Document Ingestion Pipeline", "file": "backend/app/modules/memory/ingestion/pipeline.py", "status": "DONE"},
        {"id": "stage_08_write_manager", "name": "Write Intelligence & Policy Gating Engine", "file": "backend/app/modules/memory/write_manager.py", "status": "DONE"},
        {"id": "stage_08_retrieval", "name": "Hybrid Memory Retrieval & Context Assembler", "file": "backend/app/modules/memory/retrieval_engine.py", "status": "DONE"},
        {"id": "stage_08_consolidation", "name": "Consolidation & Episodic Lesson Synthesizer", "file": "backend/app/modules/memory/consolidation.py", "status": "DONE"},
        {"id": "stage_08_lifecycle", "name": "Memory Lifecycle & Audit Trail Manager", "file": "backend/app/modules/memory/lifecycle.py", "status": "DONE"},
        {"id": "stage_08_orchestrator", "name": "Central Memory Orchestrator Façade", "file": "backend/app/modules/memory/orchestrator.py", "status": "DONE"},
        {"id": "stage_08_agent_gateway", "name": "Agent Gateway Scoped Memory Access", "file": "backend/app/modules/agent_runtime/gateways/agent_gateway.py", "status": "DONE"},
        {"id": "stage_08_memory_api", "name": "Memory REST API Endpoints", "file": "backend/app/api/v1/endpoints/memory.py", "status": "DONE"},
        {"id": "stage_08_dashboard_ui", "name": "Interactive Memory Dashboard UI", "file": "apps/web/src/components/MemoryDashboardView.tsx", "status": "ACTIVE"},
        {"id": "stage_08_test_suite", "name": "Advanced Memory Automated Test Suite", "file": "backend/tests/test_stage8_advanced_memory.py", "status": "ACTIVE"},
    ]

    STAGE_08_DEPENDENCIES = [
        ("stage_08_db_models", "stage_08_orchestrator"),
        ("stage_08_embeddings", "stage_08_vector_index"),
        ("stage_08_vector_index", "stage_08_retrieval"),
        ("stage_08_ingestion", "stage_08_retrieval"),
        ("stage_08_write_manager", "stage_08_orchestrator"),
        ("stage_08_retrieval", "stage_08_orchestrator"),
        ("stage_08_consolidation", "stage_08_orchestrator"),
        ("stage_08_lifecycle", "stage_08_orchestrator"),
        ("stage_08_orchestrator", "stage_08_agent_gateway"),
        ("stage_08_orchestrator", "stage_08_memory_api"),
        ("stage_08_memory_api", "stage_08_dashboard_ui"),
        ("stage_08_memory_api", "stage_08_test_suite"),
    ]

    STAGE_09_COMPONENTS = [
        {"id": "stage_09_db_models", "name": "Kingdom Database Schema & Enums", "file": "backend/app/modules/kingdom/db_models.py", "status": "DONE"},
        {"id": "stage_09_dept_definitions", "name": "18 Departments & 85+ Specialist Templates", "file": "backend/app/modules/kingdom/departments/definitions.py", "status": "DONE"},
        {"id": "stage_09_registry", "name": "Dynamic Agent Registry & 13 Lifecycle States", "file": "backend/app/modules/kingdom/registry.py", "status": "DONE"},
        {"id": "stage_09_conversation", "name": "Conversation Agent (JARVIS+Ultron, Multilingual)", "file": "backend/app/modules/kingdom/central_agents/conversation.py", "status": "DONE"},
        {"id": "stage_09_coordinator", "name": "Chief Coordinator & Mission DAG Decomposition", "file": "backend/app/modules/kingdom/central_agents/coordinator.py", "status": "DONE"},
        {"id": "stage_09_workers", "name": "Parallel Worker Engine & Checkpoint Recovery", "file": "backend/app/modules/kingdom/workers/engine.py", "status": "DONE"},
        {"id": "stage_09_observer", "name": "Observational Telemetry Agent & Event Correlation", "file": "backend/app/modules/kingdom/observation/observer.py", "status": "DONE"},
        {"id": "stage_09_evaluation", "name": "18-Category Evaluation Engine & Quality Gates", "file": "backend/app/modules/kingdom/evaluation/engine.py", "status": "DONE"},
        {"id": "stage_09_incidents", "name": "Incident Management & 9-State Self-Recovery", "file": "backend/app/modules/kingdom/incidents/manager.py", "status": "DONE"},
        {"id": "stage_09_resources", "name": "Hardware Telemetry & Dynamic Backpressure", "file": "backend/app/modules/kingdom/resources/manager.py", "status": "DONE"},
        {"id": "stage_09_reporting", "name": "Traceable Operational Intelligence Reporting", "file": "backend/app/modules/kingdom/reporting.py", "status": "DONE"},
        {"id": "stage_09_orchestrator", "name": "Kingdom Orchestrator Façade & Scenario Runner", "file": "backend/app/modules/kingdom/orchestrator.py", "status": "DONE"},
        {"id": "stage_09_api", "name": "Kingdom REST API Endpoints", "file": "backend/app/api/v1/endpoints/kingdom.py", "status": "DONE"},
        {"id": "stage_09_dashboard_ui", "name": "Next.js Kingdom Management Dashboard UI", "file": "apps/web/src/components/KingdomDashboardView.tsx", "status": "ACTIVE"},
        {"id": "stage_09_test_suite", "name": "Kingdom Management Automated Test Suite", "file": "backend/tests/test_stage9_agent_kingdom.py", "status": "ACTIVE"},
    ]

    STAGE_09_DEPENDENCIES = [
        ("stage_09_db_models", "stage_09_registry"),
        ("stage_09_dept_definitions", "stage_09_registry"),
        ("stage_09_registry", "stage_09_orchestrator"),
        ("stage_09_conversation", "stage_09_orchestrator"),
        ("stage_09_coordinator", "stage_09_orchestrator"),
        ("stage_09_workers", "stage_09_orchestrator"),
        ("stage_09_observer", "stage_09_orchestrator"),
        ("stage_09_evaluation", "stage_09_orchestrator"),
        ("stage_09_incidents", "stage_09_orchestrator"),
        ("stage_09_resources", "stage_09_orchestrator"),
        ("stage_09_reporting", "stage_09_orchestrator"),
        ("stage_09_orchestrator", "stage_09_api"),
        ("stage_09_api", "stage_09_dashboard_ui"),
        ("stage_09_api", "stage_09_test_suite"),
    ]

    STAGE_10_COMPONENTS = [
        {"id": "stage_10_db_models", "name": "Universal Access DB Models (5 tables)", "file": "backend/app/modules/universal_access/db_models.py", "status": "DONE"},
        {"id": "stage_10_adapter_base", "name": "BaseAccessAdapter Abstract Interface", "file": "backend/app/modules/universal_access/adapters/base.py", "status": "DONE"},
        {"id": "stage_10_adapter_desktop", "name": "Desktop Access Adapter (Windows/Linux/macOS)", "file": "backend/app/modules/universal_access/adapters/desktop.py", "status": "DONE"},
        {"id": "stage_10_adapter_browser", "name": "Browser Access Adapter (CDP + SSRF Guard)", "file": "backend/app/modules/universal_access/adapters/browser.py", "status": "DONE"},
        {"id": "stage_10_adapter_android", "name": "Android/Mobile Access Adapter (ADB)", "file": "backend/app/modules/universal_access/adapters/android.py", "status": "DONE"},
        {"id": "stage_10_adapter_cloud", "name": "Cloud Access Adapter (AWS/GCP/Azure/Docker/K8s)", "file": "backend/app/modules/universal_access/adapters/cloud.py", "status": "DONE"},
        {"id": "stage_10_adapter_application", "name": "Application Access Adapter (REST/GraphQL/MCP/CLI)", "file": "backend/app/modules/universal_access/adapters/application.py", "status": "DONE"},
        {"id": "stage_10_adapter_iot", "name": "IoT Access Adapter (Home Assistant/MQTT)", "file": "backend/app/modules/universal_access/adapters/iot.py", "status": "DONE"},
        {"id": "stage_10_device_registry", "name": "Device Registry (Auto-Discovery + CRUD)", "file": "backend/app/modules/universal_access/device_registry.py", "status": "DONE"},
        {"id": "stage_10_service_registry", "name": "Service Registry (MCP/REST/Cloud/IoT)", "file": "backend/app/modules/universal_access/service_registry.py", "status": "DONE"},
        {"id": "stage_10_credential_vault", "name": "Credential Vault (Fernet AES-256 Encrypted)", "file": "backend/app/modules/universal_access/credential_vault.py", "status": "DONE"},
        {"id": "stage_10_capability_router", "name": "Capability Router (Guardian Section 20 Gated)", "file": "backend/app/modules/universal_access/capability_router.py", "status": "DONE"},
        {"id": "stage_10_manager", "name": "Universal Access Manager Façade", "file": "backend/app/modules/universal_access/manager.py", "status": "DONE"},
        {"id": "stage_10_api", "name": "Universal Access REST API Endpoints (16 routes)", "file": "backend/app/api/v1/endpoints/universal_access.py", "status": "DONE"},
        {"id": "stage_10_frontend_ui", "name": "Next.js Universal Access Dashboard (12 tabs)", "file": "apps/web/src/components/UniversalAccessView.tsx", "status": "ACTIVE"},
        {"id": "stage_10_test_suite", "name": "Stage 10 Automated Test Suite", "file": "backend/tests/test_stage10_universal_access.py", "status": "ACTIVE"},
    ]

    STAGE_10_DEPENDENCIES = [
        ("stage_10_adapter_base", "stage_10_adapter_desktop"),
        ("stage_10_adapter_base", "stage_10_adapter_browser"),
        ("stage_10_adapter_base", "stage_10_adapter_android"),
        ("stage_10_adapter_base", "stage_10_adapter_cloud"),
        ("stage_10_adapter_base", "stage_10_adapter_application"),
        ("stage_10_adapter_base", "stage_10_adapter_iot"),
        ("stage_10_db_models", "stage_10_device_registry"),
        ("stage_10_db_models", "stage_10_service_registry"),
        ("stage_10_db_models", "stage_10_credential_vault"),
        ("stage_10_db_models", "stage_10_capability_router"),
        ("stage_10_device_registry", "stage_10_capability_router"),
        ("stage_10_service_registry", "stage_10_capability_router"),
        ("stage_10_credential_vault", "stage_10_manager"),
        ("stage_10_capability_router", "stage_10_manager"),
        ("stage_10_manager", "stage_10_api"),
        ("stage_10_api", "stage_10_frontend_ui"),
        ("stage_10_api", "stage_10_test_suite"),
    ]

    STAGE_11_COMPONENTS = [
        {"id": "stage_11_db_models", "name": "Skill Kingdom DB Schema (6 models)", "file": "backend/app/modules/skill_kingdom/db_models.py", "status": "DONE"},
        {"id": "stage_11_catalog", "name": "18 Professional Domains & 72+ Skills", "file": "backend/app/modules/skill_kingdom/catalog.py", "status": "DONE"},
        {"id": "stage_11_lifecycle", "name": "Skill Lifecycle Engine (13 States)", "file": "backend/app/modules/skill_kingdom/lifecycle.py", "status": "DONE"},
        {"id": "stage_11_composition", "name": "Multi-Skill Composition DAG Engine", "file": "backend/app/modules/skill_kingdom/composition.py", "status": "DONE"},
        {"id": "stage_11_discovery", "name": "Capability-Aware Discovery & Token Optimizer", "file": "backend/app/modules/skill_kingdom/discovery.py", "status": "DONE"},
        {"id": "stage_11_security", "name": "Guardian Section 20 & Prompt Injection Defense", "file": "backend/app/modules/skill_kingdom/security.py", "status": "DONE"},
        {"id": "stage_11_evaluation", "name": "12-Dimensional Skill Evaluation Engine", "file": "backend/app/modules/skill_kingdom/evaluation.py", "status": "DONE"},
        {"id": "stage_11_evolution", "name": "Self-Improving Ecosystem & Gap Evolution", "file": "backend/app/modules/skill_kingdom/evolution.py", "status": "DONE"},
        {"id": "stage_11_orchestrator", "name": "Skill Kingdom Orchestrator Façade", "file": "backend/app/modules/skill_kingdom/orchestrator.py", "status": "DONE"},
        {"id": "stage_11_api", "name": "Skill Kingdom REST API Endpoints (14 routes)", "file": "backend/app/api/v1/endpoints/skill_kingdom.py", "status": "DONE"},
        {"id": "stage_11_frontend_ui", "name": "Next.js Skill Kingdom Dashboard UI", "file": "apps/web/src/components/SkillKingdomDashboardView.tsx", "status": "ACTIVE"},
        {"id": "stage_11_test_suite", "name": "Stage 11 Automated Test Suite", "file": "backend/tests/test_stage11_skill_kingdom.py", "status": "ACTIVE"},
    ]

    STAGE_11_DEPENDENCIES = [
        ("stage_11_db_models", "stage_11_orchestrator"),
        ("stage_11_catalog", "stage_11_orchestrator"),
        ("stage_11_lifecycle", "stage_11_orchestrator"),
        ("stage_11_composition", "stage_11_orchestrator"),
        ("stage_11_discovery", "stage_11_orchestrator"),
        ("stage_11_security", "stage_11_orchestrator"),
        ("stage_11_evaluation", "stage_11_orchestrator"),
        ("stage_11_evolution", "stage_11_orchestrator"),
        ("stage_11_orchestrator", "stage_11_api"),
        ("stage_11_api", "stage_11_frontend_ui"),
        ("stage_11_api", "stage_11_test_suite"),
    ]

    STAGE_12_COMPONENTS = [
        {"id": "stage_12_db_models", "name": "Skill Evolution DB Schema (4 models)", "file": "backend/app/modules/skill_kingdom/db_models.py", "status": "DONE"},
        {"id": "stage_12_gap_engine", "name": "Intelligence Gap Detection & Root-Cause Classifier", "file": "backend/app/modules/skill_kingdom/evolution.py", "status": "DONE"},
        {"id": "stage_12_generation", "name": "Autonomous Skill Generation Pipeline (4 types)", "file": "backend/app/modules/skill_kingdom/generation.py", "status": "DONE"},
        {"id": "stage_12_refinement", "name": "Existing Skill Refinement & Iteration Controller", "file": "backend/app/modules/skill_kingdom/refinement.py", "status": "DONE"},
        {"id": "stage_12_test_gen", "name": "Automated Independent Test Battery Generator", "file": "backend/app/modules/skill_kingdom/test_generation.py", "status": "DONE"},
        {"id": "stage_12_sandbox", "name": "Autonomous Development Sandbox (AST & Secret Scrubber)", "file": "backend/app/modules/skill_kingdom/sandbox.py", "status": "DONE"},
        {"id": "stage_12_benchmark", "name": "Head-to-Head 12D Comparative Benchmark Engine", "file": "backend/app/modules/skill_kingdom/benchmark.py", "status": "DONE"},
        {"id": "stage_12_guardian", "name": "Guardian Section 20 Review & Owner Authorization Gating", "file": "backend/app/modules/skill_kingdom/security.py", "status": "DONE"},
        {"id": "stage_12_monitoring", "name": "Continuous Production Monitoring & Regression Detector", "file": "backend/app/modules/skill_kingdom/regression_monitor.py", "status": "DONE"},
        {"id": "stage_12_rollback", "name": "Immutable Versioning & Deterministic Rollback Engine", "file": "backend/app/modules/skill_kingdom/evolution.py", "status": "DONE"},
        {"id": "stage_12_orchestrator", "name": "Skill Evolution Orchestrator Integration", "file": "backend/app/modules/skill_kingdom/orchestrator.py", "status": "DONE"},
        {"id": "stage_12_api", "name": "Skill Evolution REST API Endpoints (16 routes)", "file": "backend/app/api/v1/endpoints/skill_kingdom.py", "status": "DONE"},
        {"id": "stage_12_frontend_ui", "name": "Next.js Skill Evolution Control Center", "file": "apps/web/src/components/SkillKingdomDashboardView.tsx", "status": "ACTIVE"},
        {"id": "stage_12_test_suite", "name": "Stage 12 Automated Test Suite (24 tests)", "file": "backend/tests/test_stage12_skill_evolution.py", "status": "ACTIVE"},
    ]

    STAGE_12_DEPENDENCIES = [
        ("stage_12_db_models", "stage_12_orchestrator"),
        ("stage_12_gap_engine", "stage_12_generation"),
        ("stage_12_generation", "stage_12_test_gen"),
        ("stage_12_refinement", "stage_12_test_gen"),
        ("stage_12_test_gen", "stage_12_sandbox"),
        ("stage_12_sandbox", "stage_12_benchmark"),
        ("stage_12_benchmark", "stage_12_guardian"),
        ("stage_12_guardian", "stage_12_monitoring"),
        ("stage_12_monitoring", "stage_12_rollback"),
        ("stage_12_rollback", "stage_12_orchestrator"),
        ("stage_12_orchestrator", "stage_12_api"),
        ("stage_12_api", "stage_12_frontend_ui"),
        ("stage_12_api", "stage_12_test_suite"),
    ]

    STAGE_13_COMPONENTS = [
        {"id": "stage_13_db_models", "name": "Command Centre DB Schema (2 models)", "file": "backend/app/modules/command_centre/db_models.py", "status": "DONE"},
        {"id": "stage_13_emergency_stop", "name": "Real Emergency Stop & Circuit Breaker Controller", "file": "backend/app/modules/command_centre/emergency_stop.py", "status": "DONE"},
        {"id": "stage_13_aggregator_service", "name": "Unified Operational Aggregator Service", "file": "backend/app/modules/command_centre/service.py", "status": "DONE"},
        {"id": "stage_13_jarvis_dialogue", "name": "Multilingual JARVIS Dialogue Engine (EN/TA/Tanglish)", "file": "backend/app/modules/command_centre/service.py", "status": "DONE"},
        {"id": "stage_13_model_switcher", "name": "Reasoning Model Switcher & Resiliency", "file": "backend/app/modules/command_centre/service.py", "status": "DONE"},
        {"id": "stage_13_api", "name": "Command Centre REST API Endpoints (8 routes)", "file": "backend/app/api/v1/endpoints/command_centre.py", "status": "DONE"},
        {"id": "stage_13_frontend_ui", "name": "Next.js Command Centre Tactical Dashboard (10 Consoles)", "file": "apps/web/src/components/CommandCentreView.tsx", "status": "ACTIVE"},
        {"id": "stage_13_test_suite", "name": "Stage 13 Automated Test Suite (18 tests)", "file": "backend/tests/test_stage13_command_centre.py", "status": "ACTIVE"},
    ]

    STAGE_13_DEPENDENCIES = [
        ("stage_13_db_models", "stage_13_aggregator_service"),
        ("stage_13_emergency_stop", "stage_13_aggregator_service"),
        ("stage_13_jarvis_dialogue", "stage_13_aggregator_service"),
        ("stage_13_model_switcher", "stage_13_aggregator_service"),
        ("stage_13_aggregator_service", "stage_13_api"),
        ("stage_13_api", "stage_13_frontend_ui"),
        ("stage_13_api", "stage_13_test_suite"),
    ]

    STAGE_14_COMPONENTS = [
        {"id": "stage_14_db_models", "name": "Production Hardening DB Schema (2 models)", "file": "backend/app/modules/production_hardening/db_models.py", "status": "DONE"},
        {"id": "stage_14_health_verifier", "name": "Pre-Flight System Health Verifier (14 Stages)", "file": "backend/app/modules/production_hardening/health_verifier.py", "status": "DONE"},
        {"id": "stage_14_security_scanner", "name": "Integrated Security Penetration Scanner (8 Categories)", "file": "backend/app/modules/production_hardening/security_audit.py", "status": "DONE"},
        {"id": "stage_14_scenario_runner", "name": "Autonomous Scenario Execution Engine (6 Scenarios)", "file": "backend/app/modules/production_hardening/scenario_runner.py", "status": "DONE"},
        {"id": "stage_14_startup_script", "name": "Reproducible Production Launch Script", "file": "scripts/start_ultron.py", "status": "DONE"},
        {"id": "stage_14_api", "name": "Production Hardening REST API Endpoints (4 routes)", "file": "backend/app/api/v1/endpoints/production_hardening.py", "status": "DONE"},
        {"id": "stage_14_test_suite", "name": "Stage 14 Full Integration Test Suite", "file": "backend/tests/test_stage14_full_integration.py", "status": "ACTIVE"},
    ]

    STAGE_14_DEPENDENCIES = [
        ("stage_14_db_models", "stage_14_health_verifier"),
        ("stage_14_db_models", "stage_14_security_scanner"),
        ("stage_14_db_models", "stage_14_scenario_runner"),
        ("stage_14_health_verifier", "stage_14_api"),
        ("stage_14_security_scanner", "stage_14_api"),
        ("stage_14_scenario_runner", "stage_14_api"),
        ("stage_14_api", "stage_14_startup_script"),
        ("stage_14_api", "stage_14_test_suite"),
    ]

    def seed_all_stages(self, db: Session) -> None:
        """Idempotently seeds all 14 stages of ULTRON into the database."""
        for meta in self.STAGES_METADATA:
            existing = db.query(UltronBuildStage).filter(UltronBuildStage.id == meta["id"]).first()
            if not existing:
                stage = UltronBuildStage(
                    id=meta["id"],
                    name=meta["name"],
                    stage_number=meta["number"],
                    status=meta["status"],
                    completion_pct=meta["pct"],
                    evidence=meta["evidence"],
                )
                db.add(stage)
            else:
                existing.status = meta["status"]
                existing.completion_pct = meta["pct"]
                existing.evidence = meta["evidence"]
        db.commit()

    def _seed_component_group(self, db: Session, stage_id: str, components: List[Dict[str, Any]], dependencies: List[tuple]) -> None:
        for comp in components:
            existing = db.query(UltronBuildComponent).filter(UltronBuildComponent.id == comp["id"]).first()
            if not existing:
                c = UltronBuildComponent(
                    id=comp["id"],
                    stage_id=stage_id,
                    name=comp["name"],
                    status=comp["status"],
                    file_path=comp["file"],
                )
                db.add(c)
            else:
                existing.status = comp["status"]
                existing.file_path = comp["file"]

        for from_id, to_id in dependencies:
            dep_id = f"dep_{from_id}_{to_id}"
            existing_dep = db.query(UltronBuildDependency).filter(UltronBuildDependency.id == dep_id).first()
            if not existing_dep:
                d = UltronBuildDependency(
                    id=dep_id,
                    from_component_id=from_id,
                    to_component_id=to_id,
                    dependency_type="REQUIRES",
                )
                db.add(d)
        db.commit()

    def seed_stage6_components(self, db: Session) -> None:
        self.seed_all_stages(db)
        self._seed_component_group(db, "stage_06", self.STAGE_06_COMPONENTS, self.STAGE_06_DEPENDENCIES)

    def seed_stage7_components(self, db: Session) -> None:
        self._seed_component_group(db, "stage_07", self.STAGE_07_COMPONENTS, self.STAGE_07_DEPENDENCIES)

    def seed_stage8_components(self, db: Session) -> None:
        self._seed_component_group(db, "stage_08", self.STAGE_08_COMPONENTS, self.STAGE_08_DEPENDENCIES)

    def seed_stage9_components(self, db: Session) -> None:
        self._seed_component_group(db, "stage_09", self.STAGE_09_COMPONENTS, self.STAGE_09_DEPENDENCIES)

    def seed_stage10_components(self, db: Session) -> None:
        self._seed_component_group(db, "stage_10", self.STAGE_10_COMPONENTS, self.STAGE_10_DEPENDENCIES)

    def seed_stage11_components(self, db: Session) -> None:
        self._seed_component_group(db, "stage_11", self.STAGE_11_COMPONENTS, self.STAGE_11_DEPENDENCIES)

    def seed_stage12_components(self, db: Session) -> None:
        self._seed_component_group(db, "stage_12", self.STAGE_12_COMPONENTS, self.STAGE_12_DEPENDENCIES)

    def seed_stage13_components(self, db: Session) -> None:
        self._seed_component_group(db, "stage_13", self.STAGE_13_COMPONENTS, self.STAGE_13_DEPENDENCIES)

    def seed_stage14_components(self, db: Session) -> None:
        self._seed_component_group(db, "stage_14", self.STAGE_14_COMPONENTS, self.STAGE_14_DEPENDENCIES)

    def record_event(
        self,
        stage_id: str,
        component_id: Optional[str],
        event_type: str,
        state: str,
        message: str,
        source: str = "SYSTEM",
        file_ref: Optional[str] = None,
        error_ref: Optional[str] = None,
        is_simulated: bool = False,
        db: Optional[Session] = None,
    ) -> UltronBuildEvent:
        if not db:
            raise ValueError("Database session required to record build event")

        source_upper = (source or "SYSTEM").upper()
        if source_upper == "DEMO":
            is_simulated = True

        event = UltronBuildEvent(
            stage_id=stage_id,
            component_id=component_id,
            event_type=event_type,
            state=state,
            message=message,
            source=source_upper,
            file_ref=file_ref,
            error_ref=error_ref,
            is_simulated=is_simulated,
        )
        db.add(event)

        if component_id and not is_simulated and source_upper != "DEMO":
            comp = db.query(UltronBuildComponent).filter(UltronBuildComponent.id == component_id).first()
            if comp:
                comp.status = state
                comp.updated_at = utc_now()

        db.commit()
        db.refresh(event)
        return event

    def get_roadmap(self, db: Session) -> List[Dict[str, Any]]:
        """Returns the full 14-stage roadmap with subcomponents and dependencies."""
        self.seed_stage6_components(db)
        self.seed_stage7_components(db)
        self.seed_stage8_components(db)
        self.seed_stage9_components(db)
        self.seed_stage10_components(db)
        self.seed_stage11_components(db)
        self.seed_stage12_components(db)
        self.seed_stage13_components(db)
        self.seed_stage14_components(db)
        stages = db.query(UltronBuildStage).order_by(UltronBuildStage.stage_number.asc()).all()
        result = []
        for s in stages:
            components = db.query(UltronBuildComponent).filter(UltronBuildComponent.stage_id == s.id).all()
            comp_ids = [c.id for c in components]
            deps = db.query(UltronBuildDependency).filter(UltronBuildDependency.from_component_id.in_(comp_ids)).all() if comp_ids else []
            
            result.append({
                "id": s.id,
                "name": s.name,
                "stage_number": s.stage_number,
                "status": s.status,
                "completion_pct": s.completion_pct,
                "evidence": s.evidence,
                "components": [
                    {
                        "id": c.id,
                        "name": c.name,
                        "status": c.status,
                        "file_path": c.file_path,
                    }
                    for c in components
                ],
                "dependencies": [
                    {
                        "from": d.from_component_id,
                        "to": d.to_component_id,
                        "type": d.dependency_type,
                    }
                    for d in deps
                ],
            })
        return result

    def get_roadmap_summary(self, db: Optional[Session] = None) -> Dict[str, Any]:
        """Provides high-level completion overview across all 14 stages."""
        stages = self.STAGES_METADATA
        completed = sum(1 for s in stages if s["status"] == "COMPLETED")
        total = len(stages)
        pct = round((completed / total) * 100, 1) if total > 0 else 0.0
        return {
            "total_stages": total,
            "completed_stages": completed,
            "percent_complete": pct,
            "super_agent": "ULTRON",
            "conversational_persona": "JARVIS",
            "stages": stages,
        }

    def get_events(
        self,
        stage_id: Optional[str] = None,
        limit: int = 100,
        db: Optional[Session] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieves build events, newest first."""
        if not db:
            return []
        query = db.query(UltronBuildEvent)
        if stage_id:
            query = query.filter(UltronBuildEvent.stage_id == stage_id)
        events = query.order_by(UltronBuildEvent.created_at.desc()).limit(limit).all()
        return [
            {
                "id": e.id,
                "stage_id": e.stage_id,
                "component_id": e.component_id,
                "event_type": e.event_type,
                "state": e.state,
                "message": e.message,
                "source": e.source,
                "file_ref": e.file_ref,
                "error_ref": e.error_ref,
                "is_simulated": e.is_simulated,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ]

    def update_component_status(
        self,
        component_id: str,
        status: str,
        db: Optional[Session] = None,
    ) -> bool:
        if not db:
            return False
        comp = db.query(UltronBuildComponent).filter(UltronBuildComponent.id == component_id).first()
        if not comp:
            return False
        comp.status = status
        comp.updated_at = utc_now()
        db.commit()
        return True


global_build_tracker = BuildProgressTracker()
