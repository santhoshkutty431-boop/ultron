"""
CREATOR OS — OpenAPI 3.1 Specification Generator for Creator Bridge
Generates docs/bridge_openapi_spec.json from the live FastAPI application definition.
"""

import json
from pathlib import Path
from backend.app.main import app


def generate_openapi_spec() -> Path:
    spec = app.openapi()
    spec["openapi"] = "3.1.0"
    spec["info"] = {
        "title": "Creator OS — Three-Way Intelligence Bridge API",
        "version": "1.0.0",
        "description": (
            "Central communication, transactional memory, and task orchestration bridge "
            "connecting ChatGPT (Strategic Reviewer), Antigravity (Implementation Agent), "
            "and Creator OS (System of Record). Enforces client-scoped RBAC, rate-limiting, "
            "idempotency via SHA-256 payload verification, and immutable audit logs. "
            "NOTE: This is a general OpenAPI 3.1 specification for client integration, "
            "not a certified Custom GPT Actions deployment."
        ),
        "contact": {
            "name": "Creator OS Engineering",
            "url": "https://github.com/creator-os/creator",
        },
    }

    # Filter to bridge endpoints
    bridge_paths = {p: v for p, v in spec.get("paths", {}).items() if "bridge" in p}
    spec["paths"] = bridge_paths

    if "components" not in spec:
        spec["components"] = {}

    spec["components"]["securitySchemes"] = {
        "BridgeBearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "cr_bridge_*",
            "description": "Cryptographically verified Bearer token issued by Creator OS Owner.",
        },
        "OAuth2AuthorizationCode": {
            "type": "oauth2",
            "description": "OAuth 2.1 authorization code flow for remote AI clients.",
            "flows": {
                "authorizationCode": {
                    "authorizationUrl": "/api/v1/bridge/oauth/authorize",
                    "tokenUrl": "/api/v1/bridge/oauth/token",
                    "scopes": {
                        "bridge:status:read": "Read project status and checkpoints",
                        "bridge:docs:read": "Read whitelisted documentation",
                        "bridge:tasks:read": "Read task queue and details",
                        "bridge:tasks:create": "Create task proposals",
                        "bridge:tasks:claim": "Claim tasks with worker lease",
                        "bridge:evidence:submit": "Submit commit and test evidence",
                        "bridge:review:submit": "Submit strategic AI reviews",
                    },
                }
            },
        },
    }

    spec["security"] = [{"BridgeBearerAuth": []}]

    out_path = Path(__file__).resolve().parents[1] / "docs" / "bridge_openapi_spec.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=2)

    return out_path


if __name__ == "__main__":
    path = generate_openapi_spec()
    print(f"Exported bridge OpenAPI 3.1 specification to {path} ({path.stat().st_size} bytes)")
