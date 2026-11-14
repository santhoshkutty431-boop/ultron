"""
ULTRON Stage 6: Intent Understanding Subsystem
Analyzes incoming requests to infer task category, complexity, required skill domains,
security implications, and determines whether the request qualifies for the direct-response fast path.
"""

import re
from typing import Any, Dict, List, Optional
from backend.app.modules.ultron_core.schemas import IntentAnalysis


class IntentEngine:
    """Interprets user intent, constraints, and task profiles."""

    SECURITY_KEYWORDS = [
        "delete", "rm -rf", "drop table", "drop database", "truncate", "destroy",
        "format", "firewall", "credential", "admin", "sudo", "secret", "password",
        "wipe", "kill -9", "chmod 777", "exploit", "malware", "compromise",
    ]

    DOMAIN_KEYWORDS = {
        "security": ["security", "audit", "vulnerability", "cve", "threat", "firewall", "stride", "auth"],
        "software_engineering": ["code", "python", "javascript", "typescript", "bug", "refactor", "function", "class", "git", "api"],
        "creative_arts": ["video", "render", "audio", "scene", "episode", "music", "script", "subtitle", "character"],
        "system_admin": ["server", "service", "docker", "deploy", "nginx", "process", "memory", "cpu", "disk"],
        "data_science": ["data", "sql", "query", "pandas", "dataset", "analytics", "statistics", "model"],
    }

    SIMPLE_QUERY_PATTERNS = [
        r"^(what|who|where|when|why|how)\s+(is|are|was|were)\b",
        r"^(hi|hello|hey|namaste|vanakkam)\b",
        r"^(tell me about|explain briefly)\b",
        r"^\d+\s*[\+\-\*\/]\s*\d+",  # basic arithmetic
    ]

    # These verbs request evidence-producing work even when the message is short.
    # They must enter the mission graph instead of being reduced to a chat reply.
    OPERATIONAL_VERBS = [
        "run", "check", "inspect", "list", "show", "capture", "read file",
        "open file", "launch", "start", "stop", "restart", "create", "build",
        "write", "edit", "organize", "analyze", "execute", "open", "search",
        "play", "browse", "navigate", "find", "google", "youtube", "youtupe",
        "listen", "watch",
    ]

    def analyze(self, user_input: str, context: Optional[Dict[str, Any]] = None) -> IntentAnalysis:
        text = (user_input or "").strip()
        lower = text.lower()

        # 1. Check Security Implications
        security_implications = any(k in lower for k in self.SECURITY_KEYWORDS)

        # 2. Match Skill Domains
        detected_domains = []
        for domain, keywords in self.DOMAIN_KEYWORDS.items():
            if any(k in lower for k in keywords):
                detected_domains.append(domain)

        # 3. Categorize Task
        if security_implications or "security" in detected_domains:
            category = "defensive_security"
        elif "software_engineering" in detected_domains:
            category = "software_engineering"
        elif "creative_arts" in detected_domains:
            category = "creative_production"
        elif "system_admin" in detected_domains:
            category = "system_administration"
        elif "data_science" in detected_domains:
            category = "data_analysis"
        else:
            category = "general_query"

        # 4. Check Direct Response Fast Path (Simple Query)
        is_simple = False
        has_operational_intent = any(re.search(rf"\b{re.escape(verb)}\b", lower) for verb in self.OPERATIONAL_VERBS)
        if len(text) < 70 and not security_implications and not has_operational_intent:
            if any(re.search(pat, lower) for pat in self.SIMPLE_QUERY_PATTERNS):
                is_simple = True
            elif len(text.split()) <= 6 and not any(k in lower for k in ["build", "create", "implement", "deploy", "analyze"]):
                is_simple = True

        if is_simple and not security_implications:
            category = "general_query"

        # 5. Calculate Complexity (1-5)
        length_factor = min(3, len(text) // 100 + 1)
        step_factor = 2 if any(w in lower for w in ["then", "after that", "and also", "finally", "step"]) else 0
        domain_factor = 1 if len(detected_domains) >= 2 else 0
        complexity = min(5, max(1, length_factor + step_factor + domain_factor))

        if is_simple:
            complexity = 1

        # 6. Estimate Steps
        estimated_steps = 1 if is_simple else max(2, complexity * 2)

        # 7. Check if clarification is needed
        needs_clarification = (complexity >= 4 and len(detected_domains) == 0 and len(text.split()) < 5)

        # 8. Required Capabilities
        required_caps = []
        if security_implications:
            required_caps.append("owner_approval_gate")
        if "software_engineering" in detected_domains:
            required_caps.append("code_execution")
        if "creative_arts" in detected_domains:
            required_caps.append("media_generation")

        return IntentAnalysis(
            task_category=category,
            required_capabilities=required_caps,
            skill_domains=detected_domains,
            complexity=complexity,
            needs_clarification=needs_clarification,
            is_simple_query=is_simple,
            estimated_steps=estimated_steps,
            security_implications=security_implications,
            notes=f"Auto-classified as {category} with complexity {complexity}/5",
        )

    def needs_clarification(self, analysis: IntentAnalysis) -> bool:
        return analysis.needs_clarification
