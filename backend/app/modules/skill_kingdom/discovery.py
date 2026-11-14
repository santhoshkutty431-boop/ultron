"""
ULTRON Stage 11: Capability-Aware Skill Discovery & Context Optimization Engine

Discovers, ranks, filters, and loads only the strictly necessary skills for a given mission.
Prevents context pollution, enforces model token budgets, and validates compatibility
with specialist agents and Guardian Section 20 permissions.
"""

import re
from typing import Any, Dict, List, Optional, Set, Tuple
from backend.app.core.logging import get_logger

logger = get_logger("ultron.skills.discovery")


class SkillDiscoveryEngine:
    """
    Intelligent skill discovery engine matching intent, departments, and specialist agents.
    """

    DEPARTMENT_KEYWORD_MAP: Dict[str, List[str]] = {
        "software_engineering": ["code", "software", "python", "kotlin", "android", "compose", "room", "api", "backend", "frontend", "react", "database", "sql"],
        "ai_model_engineering": ["llm", "model", "routing", "rag", "vector", "embedding", "quantization", "gguf", "inference", "prompt", "fine-tuning"],
        "cybersecurity": ["security", "stride", "threat", "vulnerability", "audit", "owasp", "auth", "crypto", "encryption", "harden"],
        "research_intelligence": ["research", "paper", "literature", "scientific", "study", "evidence", "citation", "academic"],
        "data_analytics": ["analytics", "data", "pipeline", "etl", "statistics", "metric", "dashboard", "bi", "sql", "query"],
        "creative_media": ["video", "audio", "ffmpeg", "image", "edit", "multitrack", "voice", "story", "media", "render"],
        "design_ui_ux": ["ui", "ux", "design", "wireframe", "wcag", "accessibility", "prototype", "tailwind", "layout", "figma"],
        "business_finance": ["finance", "financial", "budget", "cost", "roi", "business", "economics", "pricing"],
        "communication": ["writing", "email", "tamil", "tanglish", "translation", "multilingual", "documentation", "presentation"],
        "personal_productivity": ["task", "schedule", "calendar", "time", "productivity", "todo", "planning", "organize"],
        "system_administration": ["powershell", "bash", "linux", "windows", "server", "process", "storage", "admin", "sysadmin"],
        "education_learning": ["tutor", "learn", "study", "exam", "quiz", "flashcard", "curriculum", "socratic", "concept"],
        "health_information": ["medical", "health", "anatomy", "physiology", "pharmacology", "clinical", "physiotherapy", "disease"],
        "legal_research": ["legal", "law", "statutory", "regulatory", "compliance", "contract", "gdpr", "ccpa", "terms"],
        "device_iot": ["iot", "home assistant", "mqtt", "device", "sensor", "smart home", "hardware", "switch"],
        "knowledge_memory": ["memory", "knowledge", "graph", "consolidation", "triple", "contradiction", "entity"],
        "quality_testing": ["test", "testing", "pytest", "unit test", "integration", "coverage", "qa", "verification"],
        "operations_resources": ["operations", "incident", "capacity", "triage", "hardware", "monitoring", "cpu", "load"],
    }

    def __init__(self):
        pass

    def identify_departments(self, query: str) -> List[str]:
        """Maps natural language query terms to relevant Agent Kingdom departments."""
        q_lower = query.lower()
        matched_depts: List[Tuple[str, int]] = []

        for dept_id, keywords in self.DEPARTMENT_KEYWORD_MAP.items():
            score = sum(1 for kw in keywords if re.search(r'\b' + re.escape(kw) + r'\b', q_lower))
            if score > 0:
                matched_depts.append((dept_id, score))

        matched_depts.sort(key=lambda x: x[1], reverse=True)
        return [d[0] for d in matched_depts] or ["software_engineering"]

    def discover_skills_for_intent(
        self,
        query: str,
        catalog: List[Dict[str, Any]],
        target_department: Optional[str] = None,
        agent_id: Optional[str] = None,
        max_skills: int = 5,
        context_budget: int = 8000,
    ) -> Dict[str, Any]:
        """
        Filters and ranks relevant skills matching the user intent.
        Enforces token budget limits and returns only the necessary skills.
        """
        q_lower = query.lower()
        query_terms = set(re.findall(r'\w+', q_lower))
        relevant_depts = set(self.identify_departments(query))
        if target_department:
            relevant_depts.add(target_department)

        scored_skills: List[Tuple[Dict[str, Any], float, List[str]]] = []

        for skill in catalog:
            if not skill.get("is_active", True) and not skill.get("is_enabled", True):
                continue

            name = skill.get("skill_name", "").lower()
            disp = skill.get("display_name", "").lower()
            desc = skill.get("description", "").lower()
            inst = skill.get("instructions", "").lower()
            dept = skill.get("department_id", "")

            # Keyword matching score
            matched_terms = []
            score = 0.0

            # Department alignment bonus
            if dept in relevant_depts:
                score += 5.0

            # Agent compatibility bonus
            if agent_id and agent_id in skill.get("compatible_agents", []):
                score += 4.0

            for term in query_terms:
                if len(term) < 3:
                    continue
                term_score = 0.0
                if term in name:
                    term_score += 4.0
                if term in disp:
                    term_score += 3.0
                if term in desc:
                    term_score += 2.0
                if term in inst:
                    term_score += 1.0

                if term_score > 0:
                    matched_terms.append(term)
                    score += term_score

            if score > 0.0 or dept in relevant_depts:
                scored_skills.append((skill, score, matched_terms))

        scored_skills.sort(key=lambda x: x[1], reverse=True)

        # Context Budget Packing
        selected_skills: List[Dict[str, Any]] = []
        total_tokens = 0
        omitted_skills: List[str] = []

        for skill, score, terms in scored_skills:
            cost = int(skill.get("context_cost", 1500))
            if len(selected_skills) < max_skills and (total_tokens + cost) <= context_budget:
                selected_skills.append(skill)
                total_tokens += cost
            else:
                omitted_skills.append(skill.get("skill_name"))

        logger.info(
            f"Skill discovery for query '{query}': selected {len(selected_skills)} skills "
            f"({total_tokens}/{context_budget} tokens). Omitted: {len(omitted_skills)}"
        )

        return {
            "query": query,
            "relevant_departments": list(relevant_depts),
            "selected_skills": selected_skills,
            "selected_count": len(selected_skills),
            "total_context_tokens": total_tokens,
            "context_budget": context_budget,
            "omitted_skills": omitted_skills[:10],
        }


global_discovery_engine = SkillDiscoveryEngine()
