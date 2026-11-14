import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.logging import get_logger
from backend.app.modules.skills.context_manager import SkillContextManager
from backend.app.modules.skills.loader import SkillLoader
from backend.app.modules.skills.models import (
    SkillAuditRecord,
    SkillCandidate,
    SkillContext,
    SkillMetadata,
    SkillRecord,
    ValidationIssue,
)
from backend.app.modules.skills.registry import SkillRegistry
from backend.app.modules.skills.resolver import SkillResolver

logger = get_logger("creator_os.skills.service")


class UniversalSkillService:
    """
    Central service facade for ULTRON Skills System.
    Integrates registry, resolver, loader, context manager, and database audit state.
    """

    def __init__(self, skills_root: Optional[str | Path] = None):
        root = skills_root or getattr(settings, "SKILLS_DIR", None)
        if not root:
            root = Path(__file__).resolve().parents[4] / "packages" / "skills"
        self.skills_root = Path(root).expanduser().resolve()
        self.registry = SkillRegistry(self.skills_root)
        self.resolver = SkillResolver()
        self.loader = SkillLoader()
        self.context_manager = SkillContextManager()

    def discover_skills(self, db: Optional[Session] = None) -> List[SkillMetadata]:
        """Discovers all valid skills from disk and returns compact metadata only."""
        skills_dict = self.registry.refresh(db=db)
        if db is not None:
            self.sync_to_db(db)
        return list(skills_dict.values())

    def search_skills(
        self,
        query: str,
        limit: int = 8,
        include_disabled: bool = False,
        db: Optional[Session] = None,
    ) -> List[SkillCandidate]:
        """Searches skills using compact metadata only. Does not load instruction bodies."""
        if not self.registry.skills:
            self.registry.refresh(db=db)
        candidates = self.resolver.search(
            query=query,
            skills=list(self.registry.skills.values()),
            limit=limit,
            include_disabled=include_disabled,
        )
        return candidates

    def get_skill(
        self,
        name: str,
        load_instructions: bool = False,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """Retrieves skill metadata, and optionally loads full instructions."""
        if not self.registry.skills:
            self.registry.refresh(db=db)
        meta = self.registry.get(name)
        if meta is None:
            raise KeyError(f"Skill '{name}' not found.")

        result = meta.to_dict()
        if load_instructions:
            doc = self.loader.load(name, self.registry)
            result["instructions"] = doc.instructions
            result["content_hash"] = doc.content_hash
            result["size_bytes"] = doc.size_bytes

            if db is not None:
                self._record_audit(db, skill_name=name, action="LOADED", details={"size": doc.size_bytes})
        return result

    def build_context(
        self,
        skill_names: List[str],
        max_tokens: int = 8000,
        max_skills: int = 5,
        db: Optional[Session] = None,
    ) -> SkillContext:
        """Loads and bounds selected skills within token and count limits."""
        if not self.registry.skills:
            self.registry.refresh(db=db)
        ctx = self.context_manager.build_context(
            skill_names=skill_names,
            loader=self.loader,
            registry=self.registry,
            max_tokens=max_tokens,
            max_skills=max_skills,
        )
        if db is not None:
            self._record_audit(
                db,
                skill_name=",".join(skill_names),
                action="CONTEXT_BUILT",
                details={
                    "loaded_count": len(ctx.loaded_skills),
                    "estimated_tokens": ctx.estimated_tokens,
                },
            )
        return ctx

    def toggle_skill(
        self,
        name: str,
        is_enabled: bool,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """Enables or disables a skill in the database and updates active registry state."""
        if not self.registry.skills:
            self.registry.refresh(db=db)
        meta = self.registry.get(name)
        if meta is None:
            raise KeyError(f"Skill '{name}' not found.")

        if db is not None:
            rec = db.query(SkillRecord).filter(SkillRecord.name == name).first()
            if not rec:
                rec = SkillRecord(
                    name=meta.name,
                    category=meta.category,
                    description=meta.description,
                    version=meta.version,
                    status=meta.status,
                    is_enabled=is_enabled,
                    pack=meta.pack,
                    file_path=str(meta.path),
                )
                db.add(rec)
            else:
                rec.is_enabled = is_enabled
            db.commit()

            self._record_audit(
                db,
                skill_name=name,
                action="ENABLED" if is_enabled else "DISABLED",
                details={"is_enabled": is_enabled},
            )

        # Invalidate loader cache if disabled
        if not is_enabled:
            self.loader.invalidate(name)

        # Re-refresh registry
        self.registry.refresh(db=db)
        updated_meta = self.registry.get(name)
        return updated_meta.to_dict() if updated_meta else {"name": name, "is_enabled": is_enabled}

    def validate(self, db: Optional[Session] = None) -> List[ValidationIssue]:
        """Runs full validation check across skills directory."""
        issues = self.registry.validate_all(db=db)
        if issues and db is not None:
            for issue in issues:
                self._record_audit(
                    db,
                    skill_name=Path(issue.path).name,
                    action="VALIDATION_FAILED",
                    details=issue.to_dict(),
                )
        return issues

    def refresh(self, db: Optional[Session] = None) -> Dict[str, Any]:
        """Hot-reloads skills from disk, clears loader caches, and re-validates."""
        self.loader.invalidate()
        skills = self.registry.refresh(db=db)
        if db is not None:
            self.sync_to_db(db)
            self._record_audit(
                db,
                skill_name="ALL",
                action="REFRESHED",
                details={"skill_count": len(skills), "issue_count": len(self.registry.issues)},
            )
        return self.get_status(db=db)

    def get_status(self, db: Optional[Session] = None) -> Dict[str, Any]:
        """Returns diagnostic health and summary statistics for the skills subsystem."""
        if not self.registry.skills:
            self.registry.refresh(db=db)

        skills_list = list(self.registry.skills.values())
        by_category: Dict[str, int] = {}
        active_count = 0
        disabled_count = 0

        for s in skills_list:
            by_category[s.category] = by_category.get(s.category, 0) + 1
            if s.is_enabled:
                active_count += 1
            else:
                disabled_count += 1

        return {
            "status": "HEALTHY" if not self.registry.issues else "WARNING",
            "skills_root": str(self.registry.root),
            "total_skills": len(skills_list),
            "active_skills": active_count,
            "disabled_skills": disabled_count,
            "categories": by_category,
            "issues_count": len(self.registry.issues),
            "issues": [i.to_dict() for i in self.registry.issues],
        }

    def sync_to_db(self, db: Session) -> None:
        """Syncs discovered skill metadata into SQLite / PostgreSQL SkillRecord table."""
        try:
            existing = {r.name: r for r in db.query(SkillRecord).all()}
            for meta in self.registry.skills.values():
                if meta.name in existing:
                    rec = existing[meta.name]
                    rec.category = meta.category
                    rec.description = meta.description
                    rec.version = meta.version
                    rec.pack = meta.pack
                    rec.file_path = str(meta.path)
                else:
                    rec = SkillRecord(
                        name=meta.name,
                        category=meta.category,
                        description=meta.description,
                        version=meta.version,
                        status=meta.status,
                        is_enabled=meta.is_enabled,
                        pack=meta.pack,
                        file_path=str(meta.path),
                    )
                    db.add(rec)
            db.commit()
        except Exception as e:
            db.rollback()
            logger.warning(f"Failed to sync skills to DB: {e}")

    def _record_audit(
        self,
        db: Session,
        skill_name: str,
        action: str,
        actor: str = "ULTRON_CORE",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        try:
            audit = SkillAuditRecord(
                skill_name=skill_name,
                action=action,
                actor=actor,
                details_json=details or {},
            )
            db.add(audit)
            db.commit()
        except Exception as e:
            db.rollback()
            logger.warning(f"Failed to record skill audit: {e}")


# Global Singleton Instance
global_skill_service = UniversalSkillService()
