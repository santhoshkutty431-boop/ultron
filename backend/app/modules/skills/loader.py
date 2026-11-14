import hashlib
from pathlib import Path
from typing import Dict, Optional, Tuple
from backend.app.core.logging import get_logger
from backend.app.modules.skills.models import SkillDocument, SkillMetadata, SkillParseError
from backend.app.modules.skills.parser import (
    MAX_SKILL_FILE_BYTES,
    read_skill_document,
    validate_frontmatter,
)
from backend.app.modules.skills.registry import SkillRegistry

logger = get_logger("creator_os.skills.loader")


class SkillLoader:
    """
    On-demand loader for full SKILL.md instruction documents.
    Loads instructions ONLY when explicitly selected by ULTRON Core.
    Maintains memory cache keyed by skill name with mtime_ns and file size validation.
    """

    def __init__(self, max_skill_bytes: int = MAX_SKILL_FILE_BYTES):
        self.max_skill_bytes = max_skill_bytes
        # Cache: name -> (st_mtime_ns, st_size, SkillDocument)
        self._cache: Dict[str, Tuple[int, int, SkillDocument]] = {}

    def load(self, name: str, registry: SkillRegistry) -> SkillDocument:
        """Loads and returns full SkillDocument for the specified skill."""
        metadata = registry.get(name)
        if metadata is None:
            # Try refreshing once in case of newly added skill file
            registry.refresh()
            metadata = registry.get(name)
            if metadata is None:
                raise KeyError(f"Unknown or unregistered skill: '{name}'")

        path = metadata.path
        if not path.exists():
            raise FileNotFoundError(f"Skill file missing from disk: {path}")

        stat = path.stat()

        # Cache check: valid only if both modification time and file size match exactly
        cached = self._cache.get(name)
        if cached:
            mtime_ns, size_bytes, doc = cached
            if mtime_ns == stat.st_mtime_ns and size_bytes == stat.st_size:
                return doc

        if stat.st_size > self.max_skill_bytes:
            raise SkillParseError(
                f"Skill '{name}' SKILL.md exceeds maximum size limit ({self.max_skill_bytes} bytes)."
            )

        data, instructions = read_skill_document(path)
        errors = validate_frontmatter(data, path)
        if errors:
            raise SkillParseError(f"Skill '{name}' frontmatter validation failed: {'; '.join(errors)}")

        if data.get("name") != name:
            raise SkillParseError(
                f"Skill '{name}': frontmatter name '{data.get('name')}' differs from registry key."
            )

        if not instructions:
            raise SkillParseError(f"Skill '{name}': instruction body is empty.")

        digest = hashlib.sha256(path.read_bytes()).hexdigest()

        document = SkillDocument(
            metadata=metadata,
            instructions=instructions,
            content_hash=digest,
            size_bytes=stat.st_size,
            mtime_ns=stat.st_mtime_ns,
        )

        self._cache[name] = (stat.st_mtime_ns, stat.st_size, document)
        logger.debug(f"Loaded and cached skill instructions for '{name}' ({stat.st_size} bytes)")
        return document

    def invalidate(self, name: Optional[str] = None) -> None:
        """Invalidates cache for a specific skill, or clears all cached skills if name is None."""
        if name is None:
            count = len(self._cache)
            self._cache.clear()
            logger.info(f"Cleared all {count} cached skill documents.")
        else:
            if name in self._cache:
                del self._cache[name]
                logger.info(f"Invalidated cache for skill '{name}'.")

    def is_cached(self, name: str) -> bool:
        return name in self._cache
