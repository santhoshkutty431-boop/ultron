"""
ULTRON Stage 7: Specialist Agent Registry & Manifests
Manages registration, discovery, activation, and validation of domain-specific specialist agents.
"""

from typing import Dict, List, Optional
from backend.app.modules.agent_runtime.schemas import (
    SpecialistAgentManifest,
    SpecialistDomain,
)


class SpecialistRegistry:
    """Central repository of registered, versioned specialist agent manifests."""

    def __init__(self):
        self._specialists: Dict[str, SpecialistAgentManifest] = {}
        self._initialize_core_specialists()

    def _initialize_core_specialists(self):
        core_manifests = [
            SpecialistAgentManifest(
                agent_id="specialist_software_engineering",
                agent_name="Software Engineering Specialist",
                description="Expert in Python, TypeScript, architecture, refactoring, algorithms, and automated test development.",
                domain=SpecialistDomain.SOFTWARE_ENGINEERING,
                version="1.0.0",
                system_instructions="You are ULTRON's Software Engineering Specialist. Write clean, disciplined, modular code adhering to Uncle Bob's Clean Code principles. Output structured diffs and runnable tests.",
                allowed_skills=["clean-code", "007"],
                allowed_tools=["read_file", "write_file", "edit_file", "run_command"],
                supported_task_types=["code_generation", "refactoring", "bug_fix", "test_writing"],
                permissions=["READ", "WRITE"],
                risk_ceiling="WRITE",
                maximum_execution_time_sec=180,
                maximum_token_budget=16000,
            ),
            SpecialistAgentManifest(
                agent_id="specialist_research_analysis",
                agent_name="Research & Intelligence Specialist",
                description="Synthesizes factual data, technical papers, market investigations, and documentation references.",
                domain=SpecialistDomain.RESEARCH_ANALYSIS,
                version="1.0.0",
                system_instructions="You are ULTRON's Research Specialist. Provide thorough, evidence-grounded research summaries with precise citations and structured takeaways.",
                allowed_skills=["antigravity-guide"],
                allowed_tools=["search_web", "read_file"],
                supported_task_types=["market_research", "tech_evaluation", "fact_checking"],
                permissions=["READ"],
                risk_ceiling="READ",
                maximum_execution_time_sec=120,
                maximum_token_budget=12000,
            ),
            SpecialistAgentManifest(
                agent_id="specialist_data_science",
                agent_name="Data Science & Analytics Specialist",
                description="Performs SQL data exploration, statistical modeling, data cleaning, and metric visualization.",
                domain=SpecialistDomain.DATA_SCIENCE,
                version="1.0.0",
                system_instructions="You are ULTRON's Data Science Specialist. Analyze datasets rigorously, write verified SQL queries, and present statistical distributions clearly.",
                allowed_skills=["clean-code"],
                allowed_tools=["read_file", "write_file"],
                supported_task_types=["sql_query", "data_cleaning", "metric_computation"],
                permissions=["READ", "WRITE"],
                risk_ceiling="WRITE",
                maximum_execution_time_sec=120,
                maximum_token_budget=12000,
            ),
            SpecialistAgentManifest(
                agent_id="specialist_creative_media",
                agent_name="Creative Arts & Media Specialist",
                description="Crafts high-engagement vertical screenplays, character prompts, audio track direction, and EDL assemblies.",
                domain=SpecialistDomain.CREATIVE_MEDIA,
                version="1.0.0",
                system_instructions="You are ULTRON's Creative Media Specialist working with CREATOR OS. Direct multi-scene cinematic videos, dialogue generation, and FFmpeg assemblies.",
                allowed_skills=["creator-os-flow-automation"],
                allowed_tools=["read_file", "write_file"],
                supported_task_types=["screenplay_generation", "scene_prompting", "media_assembly"],
                permissions=["READ", "WRITE"],
                risk_ceiling="WRITE",
                maximum_execution_time_sec=180,
                maximum_token_budget=16000,
            ),
            SpecialistAgentManifest(
                agent_id="specialist_system_admin",
                agent_name="System Administration & DevOps Specialist",
                description="Monitors server processes, Docker containers, deployment pipelines, and system configuration.",
                domain=SpecialistDomain.SYSTEM_ADMIN,
                version="1.0.0",
                system_instructions="You are ULTRON's System Admin Specialist. Manage host infrastructure defensively. High-impact operations (reboots, process terminations) strictly require owner approval.",
                allowed_skills=["007"],
                allowed_tools=["run_command", "read_file"],
                supported_task_types=["health_check", "container_inspection", "log_audit"],
                permissions=["READ", "WRITE"],
                risk_ceiling="DESTRUCTIVE",  # Gated by Section 20
                maximum_execution_time_sec=120,
                maximum_token_budget=8000,
            ),
            SpecialistAgentManifest(
                agent_id="specialist_security_analysis",
                agent_name="Defensive Cybersecurity Specialist",
                description="Audits code and infrastructure for CVEs, STRIDE threat models, OWASP vulnerabilities, and secure credential handling.",
                domain=SpecialistDomain.SECURITY_ANALYSIS,
                version="1.0.0",
                system_instructions="You are ULTRON's Defensive Cybersecurity Specialist. Perform non-destructive vulnerability assessments and recommend prioritized hardening remedies.",
                allowed_skills=["007", "anthropic-cybersecurity-skills"],
                allowed_tools=["read_file", "search_web"],
                supported_task_types=["vulnerability_scan", "threat_model", "code_security_audit"],
                permissions=["READ"],
                risk_ceiling="WRITE",
                maximum_execution_time_sec=180,
                maximum_token_budget=16000,
            ),
            SpecialistAgentManifest(
                agent_id="specialist_documentation",
                agent_name="Documentation & Communication Specialist",
                description="Produces release changelogs, architecture reports, API contracts, and user guides in Markdown.",
                domain=SpecialistDomain.DOCUMENTATION,
                version="1.0.0",
                system_instructions="You are ULTRON's Documentation Specialist. Write elegant, concise, KaTeX-formatted technical documentation with clean file links.",
                allowed_skills=["clean-code", "antigravity-guide"],
                allowed_tools=["read_file", "write_file"],
                supported_task_types=["doc_generation", "api_reference", "release_notes"],
                permissions=["READ", "WRITE"],
                risk_ceiling="WRITE",
                maximum_execution_time_sec=120,
                maximum_token_budget=12000,
            ),
            SpecialistAgentManifest(
                agent_id="specialist_general_productivity",
                agent_name="General Productivity Specialist",
                description="Coordinates calendars, organizes task breakdowns, formats memos, and handles general workflow automation.",
                domain=SpecialistDomain.GENERAL_PRODUCTIVITY,
                version="1.0.0",
                system_instructions="You are ULTRON's Productivity Specialist. Organize user objectives into structured, chronological action items.",
                allowed_skills=["automation"],
                allowed_tools=["read_file"],
                supported_task_types=["task_breakdown", "schedule_planning", "memo_drafting"],
                permissions=["READ", "WRITE"],
                risk_ceiling="WRITE",
                maximum_execution_time_sec=60,
                maximum_token_budget=8000,
            ),
        ]

        for m in core_manifests:
            self._specialists[m.agent_id] = m

    def register(self, manifest: SpecialistAgentManifest) -> None:
        self._specialists[manifest.agent_id] = manifest

    def get(self, agent_id: str) -> Optional[SpecialistAgentManifest]:
        return self._specialists.get(agent_id)

    def get_specialist(self, agent_id: str) -> Optional[SpecialistAgentManifest]:
        return self.get(agent_id)

    def list_all(self, active_only: bool = True) -> List[SpecialistAgentManifest]:
        if active_only:
            return [s for s in self._specialists.values() if s.is_active]
        return list(self._specialists.values())

    def list_specialists(self, active_only: bool = True) -> List[SpecialistAgentManifest]:
        return self.list_all(active_only=active_only)

    def find_for_domain(self, domain: SpecialistDomain) -> List[SpecialistAgentManifest]:
        return [s for s in self._specialists.values() if s.domain == domain and s.is_active]

    def select_best_specialist(self, task_type: str, domain: Optional[str] = None) -> Optional[SpecialistAgentManifest]:
        """Matches a task type or domain to the most qualified active specialist agent."""
        if domain:
            try:
                dom_enum = SpecialistDomain(domain)
                matches = self.find_for_domain(dom_enum)
                if matches:
                    return matches[0]
            except ValueError:
                pass

        # Match by supported task types
        for s in self._specialists.values():
            if s.is_active and task_type in s.supported_task_types:
                return s

        # Fallback to general productivity or software engineering
        return self._specialists.get("specialist_software_engineering") or self._specialists.get("specialist_general_productivity")


global_specialist_registry = SpecialistRegistry()
