import re
from pathlib import Path
from typing import Any, Dict, List, Tuple
import yaml
from backend.app.modules.skills.models import SkillParseError

MAX_FRONTMATTER_BYTES = 32_768
MAX_SKILL_FILE_BYTES = 1_000_000
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def read_frontmatter(path: Path) -> Dict[str, Any]:
    """Read only the YAML frontmatter; skill instructions are NOT loaded into memory."""
    try:
        with path.open("rb") as handle:
            first = handle.readline()
            if first.strip() != b"---":
                raise SkillParseError("SKILL.md must start with YAML frontmatter (---).")
            raw = bytearray()
            while len(raw) <= MAX_FRONTMATTER_BYTES:
                line = handle.readline()
                if not line:
                    raise SkillParseError("YAML frontmatter is not terminated by ---.")
                if line.strip() == b"---":
                    break
                raw.extend(line)
            if len(raw) > MAX_FRONTMATTER_BYTES:
                raise SkillParseError("YAML frontmatter exceeds the size limit (32KB).")
        data = yaml.safe_load(raw.decode("utf-8")) or {}
    except UnicodeDecodeError as exc:
        raise SkillParseError("Frontmatter is not valid UTF-8.") from exc
    except yaml.YAMLError as exc:
        raise SkillParseError(f"Invalid YAML frontmatter: {exc}") from exc
    if not isinstance(data, dict):
        raise SkillParseError("Frontmatter must be a YAML mapping.")
    return data


def read_skill_document(path: Path) -> Tuple[Dict[str, Any], str]:
    """Reads full SKILL.md file and splits into metadata dictionary and instruction body."""
    size = path.stat().st_size
    if size > MAX_SKILL_FILE_BYTES:
        raise SkillParseError(f"SKILL.md exceeds the configured size limit ({MAX_SKILL_FILE_BYTES} bytes).")
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise SkillParseError("Skill document is not valid UTF-8.") from exc
    if not text.startswith("---"):
        raise SkillParseError("SKILL.md must start with YAML frontmatter (---).")
    parts = text.split("---", 2)
    if len(parts) != 3 or parts[0].strip():
        raise SkillParseError("Malformed YAML frontmatter delimiters.")
    try:
        metadata = yaml.safe_load(parts[1]) or {}
    except yaml.YAMLError as exc:
        raise SkillParseError(f"Invalid YAML frontmatter in document: {exc}") from exc
    if not isinstance(metadata, dict):
        raise SkillParseError("Frontmatter must be a YAML mapping.")
    instructions = parts[2].strip()
    return metadata, instructions


def validate_frontmatter(data: Dict[str, Any], path: Path) -> List[str]:
    """Validates required frontmatter schema rules."""
    errors: List[str] = []
    name = data.get("name")
    description = data.get("description")

    if not isinstance(name, str) or not NAME_RE.fullmatch(name):
        errors.append("'name' is required and must be a lowercase hyphenated identifier (e.g. 'code-generation').")
    if not isinstance(description, str) or not description.strip():
        errors.append("'description' is required and must be a non-empty string.")
    elif len(description) > 1024:
        errors.append("'description' must be 1024 characters or fewer.")
    if "metadata" in data and not isinstance(data["metadata"], dict):
        errors.append("'metadata', when present, must be a mapping.")
    return errors
