"""
CREATOR OS — Safe Whitelisted Documentation Registry
Guarantees strict security boundaries:
- Explicit allowlist of permitted architecture and project specifications.
- Symlink resolution and path canonicalization.
- Traversal rejection (is_relative_to).
- Zero exposure of source files, environment variables (.env), or private credentials.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional
import os
from backend.app.core.config import settings
from backend.app.modules.bridge.exceptions import AccessDeniedError, DocumentNotFoundError

# Project Root Directory
PROJECT_ROOT = Path(__file__).resolve().parents[4]

APPROVED_EXPLICIT_ROOT_DOCS = {
    "README.md": "Project README and overview",
    "ARCHITECTURE.md": "Core system architecture and modular breakdown",
    "BRAIN_ARCHITECTURE.md": "Creator Brain intelligence engine specification",
    "DATA_MODEL.md": "Database schemas and relationship dictionary",
    "DECISIONS.md": "Architectural Decision Records (ADRs)",
    "DISASTER_RECOVERY.md": "Disaster recovery, backup and restore runbooks",
    "KNOWN_ISSUES.md": "Documented limitations and open tickets",
    "PROVIDER_CAPABILITY_MATRIX.md": "External AI and social API capability matrix",
    "REQUIREMENTS_TRACEABILITY.md": "Section-by-section requirement traceability",
    "ROADMAP.md": "Project milestone roadmap",
    "SECURITY.md": "Security posture and policy",
    "SECURITY_AUDIT.md": "Security audit findings",
    "TEST_INVENTORY.md": "Automated test suite inventory",
    "WORKFLOWS.md": "Operational development workflows",
    "CREATOR_BRIDGE_ARCHITECTURE.md": "Three-way intelligence bridge architecture specification",
    "CREATOR_BRIDGE_STAGE_1_REPORT.md": "Stage 1 bridge verification report",
    "CREATOR_BRIDGE_STAGE_2_REPORT.md": "Stage 2 bridge verification report",
    "CREATOR_OS_STAGE_3A_LOCAL_OPERATOR_REPORT.md": "Stage 3A local operator connection report",
    "CREATOR_OS_START_TO_FINISH_BUILDER_PROJECT.md": "Master builder specification",
    "CREATOR_OS_ANTIGRAVITY_FINAL_PROMPT.md": "Antigravity execution prompt",
}

APPROVED_DOC_DIRECTORIES = [
    PROJECT_ROOT / "docs",
]


class SafeDocumentationRegistry:
    """Safe, sandboxed access provider for project documentation."""

    def __init__(self, root_dir: Optional[Path] = None):
        self.root_dir = (root_dir or PROJECT_ROOT).resolve()

    def list_approved_documents(self) -> List[Dict[str, str]]:
        """Lists all authorized documentation files with metadata."""
        docs = []

        # 1. Root whitelisted files
        for filename, desc in APPROVED_EXPLICIT_ROOT_DOCS.items():
            doc_path = self.root_dir / filename
            if not doc_path.exists():
                # Check in docs/
                doc_path = self.root_dir / "docs" / filename
            if doc_path.exists() and doc_path.is_file():
                rel = doc_path.relative_to(self.root_dir).as_posix()
                docs.append({
                    "name": filename,
                    "relative_path": rel,
                    "description": desc,
                    "size_bytes": doc_path.stat().st_size,
                })

        # 2. Files in docs/ directory
        docs_dir = self.root_dir / "docs"
        if docs_dir.exists() and docs_dir.is_dir():
            for p in sorted(docs_dir.rglob("*.md")):
                if p.is_file():
                    rel = p.relative_to(self.root_dir).as_posix()
                    # avoid duplicates
                    if not any(d["relative_path"] == rel for d in docs):
                        docs.append({
                            "name": p.name,
                            "relative_path": rel,
                            "description": f"Documentation artifact in {p.parent.name}",
                            "size_bytes": p.stat().st_size,
                        })

        return docs

    def resolve_and_validate_path(self, doc_identifier: str) -> Path:
        """
        Validates that requested document identifier matches an approved doc
        and does not escape the project documentation sandbox.
        """
        # Block obvious directory traversal sequences
        if ".." in doc_identifier or doc_identifier.startswith("/") or doc_identifier.startswith("\\"):
            raise AccessDeniedError(f"Directory traversal sequences are strictly forbidden: {doc_identifier}")

        # Check explicit root docs (either directly in root or in docs/)
        if doc_identifier in APPROVED_EXPLICIT_ROOT_DOCS:
            target_path = (self.root_dir / doc_identifier).resolve()
            if not target_path.exists():
                target_path = (self.root_dir / "docs" / doc_identifier).resolve()
            if not target_path.exists():
                raise DocumentNotFoundError(f"Allowlisted document '{doc_identifier}' not found on disk.")
            return target_path

        # Check relative path directly or within docs/
        target_path = (self.root_dir / doc_identifier).resolve()
        if not target_path.exists():
            target_path = (self.root_dir / "docs" / doc_identifier).resolve()

        # Enforce path canonicalization and containment
        try:
            is_inside_root = target_path.is_relative_to(self.root_dir)
        except AttributeError:
            is_inside_root = str(target_path).startswith(str(self.root_dir))

        if not is_inside_root:
            raise AccessDeniedError(f"Access denied: Path '{doc_identifier}' escapes project root boundary.")

        # Ensure target file is either an explicit root doc or inside docs/
        is_in_docs = False
        for allowed_dir in APPROVED_DOC_DIRECTORIES:
            try:
                if target_path.is_relative_to(allowed_dir.resolve()):
                    is_in_docs = True
                    break
            except Exception:
                pass

        if not is_in_docs and target_path.name not in APPROVED_EXPLICIT_ROOT_DOCS:
            raise AccessDeniedError(f"Access denied: '{doc_identifier}' is not in approved documentation paths.")

        # Must end with .md
        if target_path.suffix.lower() != ".md":
            raise AccessDeniedError("Access denied: Only markdown (.md) documents may be retrieved via the bridge.")

        if not target_path.exists() or not target_path.is_file():
            raise DocumentNotFoundError(f"Document '{doc_identifier}' not found.")

        return target_path

    def read_document(self, doc_identifier: str) -> Dict[str, str]:
        """Safely reads approved documentation content."""
        file_path = self.resolve_and_validate_path(doc_identifier)
        try:
            content = file_path.read_text(encoding="utf-8")
        except Exception as e:
            raise DocumentNotFoundError(f"Failed to read document '{doc_identifier}': {e}")

        rel_path = file_path.relative_to(self.root_dir).as_posix()
        return {
            "name": file_path.name,
            "relative_path": rel_path,
            "size_bytes": file_path.stat().st_size,
            "content": content,
        }


ALLOWED_MEDIA_EXTENSIONS = {
    ".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v",
    ".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg",
    ".ass", ".srt", ".vtt", ".png", ".jpg", ".jpeg", ".json",
}
SENSITIVE_FILENAMES = {".env", ".env.local", ".env.production", "operator_token"}


class SafeMediaDirectoryRegistry:
    """
    Allowlisted local media directory inspector for the local operator.
    Strictly forbids traversal and blocks access outside approved media/storage folders.
    """

    def __init__(self, allowed_roots: Optional[List[Path]] = None):
        if allowed_roots is not None:
            self.allowed_roots = [Path(p).resolve() for p in allowed_roots]
        else:
            roots: List[Path] = [
                Path(settings.LOCAL_STORAGE_DIR).resolve(),
                (Path.home() / "Videos").resolve(),
            ]
            extra = os.environ.get("CREATOR_OS_ALLOWED_MEDIA_DIRS", "")
            for raw in extra.split(os.pathsep):
                cleaned = raw.strip()
                if cleaned:
                    roots.append(Path(cleaned).resolve())
            # Deduplicate preserving order
            seen = set()
            unique_roots: List[Path] = []
            for r in roots:
                if str(r) not in seen:
                    seen.add(str(r))
                    unique_roots.append(r)
            self.allowed_roots = unique_roots

    def resolve_allowed_dir(self, requested_path: Optional[str] = None) -> Path:
        if not requested_path or not requested_path.strip():
            return self.allowed_roots[0]

        if ".." in requested_path:
            raise AccessDeniedError(f"Directory traversal is forbidden: {requested_path}")

        candidate = Path(requested_path).expanduser().resolve()
        for root in self.allowed_roots:
            try:
                if candidate == root or candidate.is_relative_to(root):
                    for part in candidate.parts:
                        if part.startswith(".git") or part.startswith(".gemini") or part.lower() in SENSITIVE_FILENAMES:
                            raise AccessDeniedError(f"Access denied to protected directory/file: {requested_path}")
                    return candidate
            except AccessDeniedError:
                raise
            except Exception:
                continue

        raise AccessDeniedError(
            f"Access denied: '{requested_path}' is outside the allowlisted media directories."
        )

    def resolve_allowed_file(self, requested_path: str) -> Path:
        """Validates that a local file path resides inside an allowlisted directory and is a regular file."""
        if not requested_path or not str(requested_path).strip():
            raise AccessDeniedError("Media file path cannot be empty.")
        resolved = self.resolve_allowed_dir(requested_path)
        if not resolved.exists() or not resolved.is_file():
            raise FileNotFoundError(f"Media file not found: {resolved}")
        return resolved

    def list_allowed_roots(self) -> List[Dict[str, Any]]:
        return [
            {
                "path": str(root),
                "exists": root.exists() and root.is_dir(),
            }
            for root in self.allowed_roots
        ]

    def list_media_files(
        self,
        directory: Optional[str] = None,
        limit: int = 50,
        media_only: bool = True,
    ) -> Dict[str, Any]:
        target_dir = self.resolve_allowed_dir(directory)
        clamped_limit = max(1, min(int(limit), 200))
        if not target_dir.exists() or not target_dir.is_dir():
            return {
                "directory": str(target_dir),
                "exists": False,
                "allowed_roots": self.list_allowed_roots(),
                "files": [],
            }

        files: List[Dict[str, Any]] = []
        for entry in sorted(target_dir.rglob("*")):
            if not entry.is_file():
                continue
            if entry.name.startswith(".") or entry.name.lower() in SENSITIVE_FILENAMES:
                continue
            if media_only and entry.suffix.lower() not in ALLOWED_MEDIA_EXTENSIONS:
                continue
            st = entry.stat()
            files.append({
                "name": entry.name,
                "full_path": str(entry.resolve()),
                "relative_path": entry.relative_to(target_dir).as_posix(),
                "extension": entry.suffix.lower(),
                "size_bytes": st.st_size,
                "modified_epoch": st.st_mtime,
            })
            if len(files) >= clamped_limit:
                break

        return {
            "directory": str(target_dir),
            "exists": True,
            "media_only": media_only,
            "allowed_roots": self.list_allowed_roots(),
            "count": len(files),
            "files": files,
        }
