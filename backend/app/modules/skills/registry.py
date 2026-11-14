from pathlib import Path
from typing import Dict, List, Optional, Set
from sqlalchemy.orm import Session
from backend.app.core.logging import get_logger
from backend.app.modules.skills.models import SkillMetadata, SkillRecord, ValidationIssue
from backend.app.modules.skills.parser import (
    read_frontmatter,
    validate_frontmatter,
    SkillParseError,
)

logger = get_logger("creator_os.skills.registry")


class SkillRegistry:
    """
    Filesystem-backed metadata registry for ULTRON skills.
    Indexes only compact metadata, NEVER full instruction documents into memory.
    """

    def __init__(self, skills_root: str | Path):
        self.root = Path(skills_root).expanduser().resolve()
        self._skills: Dict[str, SkillMetadata] = {}
        self._issues: List[ValidationIssue] = []

    @property
    def skills(self) -> Dict[str, SkillMetadata]:
        return dict(self._skills)

    @property
    def issues(self) -> List[ValidationIssue]:
        return list(self._issues)

    def refresh(self, db: Optional[Session] = None) -> Dict[str, SkillMetadata]:
        """
        Scans the configured skills root, validates frontmatter, applies DB overrides,
        and indexes compact metadata.
        """
        self._skills.clear()
        self._issues.clear()

        if not self.root.exists():
            self.root.mkdir(parents=True, exist_ok=True)
        if not self.root.is_dir():
            raise NotADirectoryError(f"Configured skills root is not a directory: {self.root}")

        # Pre-fetch DB status/enabled overrides if database session is provided
        db_records: Dict[str, SkillRecord] = {}
        if db is not None:
            try:
                for rec in db.query(SkillRecord).all():
                    db_records[rec.name] = rec
            except Exception as e:
                logger.warning(f"Failed to query SkillRecord table: {e}")

        seen_paths: Set[Path] = set()

        for path in sorted(self.root.rglob("SKILL.md")):
            str_path = str(path)
            try:
                resolved = path.resolve(strict=True)
                # Containment check: prevent path traversal out of skills root
                if not resolved.is_relative_to(self.root):
                    self._issues.append(
                        ValidationIssue(
                            path=str_path,
                            severity="error",
                            message="Skill path escapes the configured skills root.",
                        )
                    )
                    continue

                # Symlink check: block symlink escapes
                if path.is_symlink():
                    self._issues.append(
                        ValidationIssue(
                            path=str_path,
                            severity="error",
                            message="Symlinked SKILL.md files are not accepted.",
                        )
                    )
                    continue

                if resolved in seen_paths:
                    continue
                seen_paths.add(resolved)

                # Parse frontmatter only
                data = read_frontmatter(path)
                errors = validate_frontmatter(data, path)
                if errors:
                    for err in errors:
                        self._issues.append(
                            ValidationIssue(path=str_path, severity="error", message=err)
                        )
                    continue

                name = data["name"]
                if name in self._skills:
                    self._issues.append(
                        ValidationIssue(
                            path=str_path,
                            severity="error",
                            message=f"Duplicate skill name '{name}'. Silently shadowing duplicates is blocked.",
                        )
                    )
                    continue

                custom = data.get("metadata") or {}
                tags = custom.get("tags", [])
                if not isinstance(tags, list):
                    tags = []

                # Resolve category: metadata.category, or fallback to parent folder name
                category = custom.get("category")
                if not category:
                    # e.g., packages/skills/coding-development/debugging/SKILL.md -> coding-development
                    rel_parts = resolved.relative_to(self.root).parts
                    if len(rel_parts) >= 2:
                        category = rel_parts[0]
                    else:
                        category = path.parent.name

                pack = str(custom.get("pack", "ultron-basic"))
                version = str(custom.get("version", "1.0.0"))
                base_status = str(custom.get("status", "draft"))

                # Apply DB overrides if present
                is_enabled = True
                status = base_status
                if name in db_records:
                    rec = db_records[name]
                    is_enabled = bool(rec.is_enabled)
                    status = str(rec.status)

                metadata = SkillMetadata(
                    name=name,
                    description=data["description"].strip(),
                    path=resolved,
                    category=str(category),
                    version=version,
                    status=status,
                    tags=tuple(str(t) for t in tags),
                    pack=pack,
                    is_enabled=is_enabled,
                )
                self._skills[name] = metadata

            except (OSError, SkillParseError) as exc:
                self._issues.append(
                    ValidationIssue(path=str_path, severity="error", message=str(exc))
                )

        logger.info(
            f"SkillRegistry refreshed: {len(self._skills)} skills indexed, {len(self._issues)} issues."
        )
        return self.skills

    def get(self, name: str) -> Optional[SkillMetadata]:
        """Returns metadata for the skill by name if registered."""
        return self._skills.get(name)

    def validate_all(self, db: Optional[Session] = None) -> List[ValidationIssue]:
        """Refreshes the registry and returns all validation issues."""
        self.refresh(db=db)
        return self.issues
