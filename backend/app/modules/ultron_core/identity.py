"""
ULTRON Stage 6: Central Identity Integration
Binds permanent identity and directives into ULTRON Core.
Extends Stage 5's UltronIdentityConfig without modifying the underlying provider module.
"""

from typing import Any, Dict, List
from backend.app.modules.ai_intelligence.identity import global_ultron_identity, UltronIdentityConfig


def get_core_directives() -> Dict[str, Any]:
    """Returns permanent core identity directives, operating principles, and safety boundaries."""
    return {
        "name": global_ultron_identity.assistant_name,
        "title": global_ultron_identity.title,
        "system_role": global_ultron_identity.system_role,
        "operating_principles": list(global_ultron_identity.operating_principles),
        "bilingual_support": ["English", "Tamil", "Tanglish", "Hindi"],
        "security_boundaries": global_ultron_identity.security_boundaries,
        "governance_rule": "Section 20 Human Approval required for DESTRUCTIVE and EXTERNAL_ACTION operations.",
        "authority_model": "Single Central Intelligence. Models are swappable reasoning engines. Skills supply domain knowledge.",
    }


def get_stage_identity_summary() -> Dict[str, str]:
    """Returns concise identity status summary for health checks and API status."""
    return {
        "assistant_name": global_ultron_identity.assistant_name,
        "title": global_ultron_identity.title,
        "status": "SOVEREIGN",
        "authority": "CENTRAL_CORE",
    }
