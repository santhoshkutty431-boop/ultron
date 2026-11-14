import re
from typing import List, Set
from backend.app.modules.skills.models import SkillCandidate, SkillMetadata

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#.-]{1,}")


def tokenize(text: str) -> List[str]:
    """Tokenize lowercased alphanumeric words and identifiers."""
    return TOKEN_RE.findall(text.lower())


def term_matches(q: str, t: str) -> bool:
    """Matches exact terms or root stems for terms of length >= 4."""
    if q == t:
        return True
    if len(q) >= 4 and len(t) >= 4:
        if q in t or t in q:
            return True
        if q[:4] == t[:4]:
            return True
    return False


def find_matched_terms(query_terms: Set[str], target_terms: Set[str]) -> Set[str]:
    matched = set()
    for q in query_terms:
        for t in target_terms:
            if term_matches(q, t):
                matched.add(q)
                break
    return matched


class SkillResolver:
    """
    Metadata candidate matcher for ULTRON.
    Ranks compact metadata by relevance score.
    ULTRON's central Core / LLM remains the final selector; the matcher does NOT auto-activate.
    """

    def search(
        self,
        query: str,
        skills: List[SkillMetadata],
        limit: int = 8,
        include_disabled: bool = False,
    ) -> List[SkillCandidate]:
        query_terms = set(tokenize(query))
        if not query_terms:
            return []

        results: List[SkillCandidate] = []
        for skill in skills:
            if not include_disabled and not skill.is_enabled:
                continue

            name_terms = set(tokenize(skill.name))
            tag_terms = set(tokenize(" ".join(skill.tags)))
            category_terms = set(tokenize(skill.category))
            desc_terms = set(tokenize(skill.description))

            all_skill_terms = name_terms | tag_terms | category_terms | desc_terms
            matched = find_matched_terms(query_terms, all_skill_terms)
            if not matched:
                continue

            # Weighted scoring
            name_matches = find_matched_terms(query_terms, name_terms)
            tag_matches = find_matched_terms(query_terms, tag_terms)
            category_matches = find_matched_terms(query_terms, category_terms)
            desc_matches = find_matched_terms(query_terms, desc_terms)

            base_coverage = len(matched) / max(1, len(query_terms))
            score = (
                base_coverage
                + (0.50 * len(name_matches))
                + (0.35 * len(tag_matches))
                + (0.25 * len(category_matches))
                + (0.15 * len(desc_matches))
            )

            # Build human-readable rationale
            rationale_parts = []
            if name_matches:
                rationale_parts.append(f"Name matched: {', '.join(sorted(name_matches))}")
            if tag_matches:
                rationale_parts.append(f"Tags matched: {', '.join(sorted(tag_matches))}")
            if category_matches:
                rationale_parts.append(f"Category matched: {', '.join(sorted(category_matches))}")
            if desc_matches and not (name_matches or tag_matches):
                rationale_parts.append(f"Description matched: {', '.join(sorted(desc_matches))}")

            rationale = "; ".join(rationale_parts) if rationale_parts else f"Terms matched: {', '.join(sorted(matched))}"

            results.append(
                SkillCandidate(
                    metadata=skill,
                    score=round(score, 4),
                    matched_terms=tuple(sorted(matched)),
                    match_rationale=rationale,
                )
            )

        # Sort primarily by score descending, secondarily by name ascending
        results.sort(key=lambda item: (-item.score, item.metadata.name))
        return results[: max(1, limit)]
