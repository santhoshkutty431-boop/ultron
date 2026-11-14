from typing import Iterable, List, Set
from backend.app.core.logging import get_logger
from backend.app.modules.skills.loader import SkillLoader
from backend.app.modules.skills.models import SkillContext, SkillContextBudgetError
from backend.app.modules.skills.registry import SkillRegistry

logger = get_logger("creator_os.skills.context_manager")


class SkillContextManager:
    """
    Assembles a bounded context of selected skill instructions for ULTRON.
    Enforces skill count and token budgets strictly.
    NEVER silently truncates instructions: raises SkillContextBudgetError if budget is exceeded.
    """

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Conservative token estimation (~4 characters per token)."""
        return max(1, (len(text) + 3) // 4)

    def build_context(
        self,
        skill_names: Iterable[str],
        loader: SkillLoader,
        registry: SkillRegistry,
        *,
        max_tokens: int = 8000,
        max_skills: int = 5,
        include_headers: bool = True,
    ) -> SkillContext:
        """
        Loads only explicitly selected skills in deterministic order.
        Enforces both token budget and max_skills constraint without silent truncation.
        """
        context = SkillContext(budget_tokens=max_tokens, max_skills=max_skills)
        seen: Set[str] = set()
        ordered_candidates: List[str] = []

        for name in skill_names:
            if name not in seen:
                seen.add(name)
                ordered_candidates.append(name)

        if len(ordered_candidates) > max_skills:
            excess = ordered_candidates[max_skills:]
            raise SkillContextBudgetError(
                f"Selected {len(ordered_candidates)} skills, which exceeds max_skills limit of {max_skills}. "
                f"Excess skills omitted: {', '.join(excess)}. Select fewer skills."
            )

        for name in ordered_candidates:
            # Check enabled state in metadata
            meta = registry.get(name)
            if meta and not meta.is_enabled:
                context.omitted_skills.append(name)
                logger.warning(f"Skill '{name}' is disabled and will not be loaded into context.")
                continue

            doc = loader.load(name, registry)
            header = f"\n## Skill: {name} (Category: {doc.metadata.category})\n" if include_headers else ""
            block = header + doc.instructions
            token_estimate = self.estimate_tokens(block)

            if context.estimated_tokens + token_estimate > max_tokens:
                context.omitted_skills.append(name)
                continue

            context.loaded_skills.append(doc)
            context.estimated_tokens += token_estimate

        if context.omitted_skills:
            omitted_list = ", ".join(context.omitted_skills)
            raise SkillContextBudgetError(
                f"Skill context budget of {max_tokens} tokens exceeded. Omitted skills: [{omitted_list}]. "
                f"Current estimated tokens: {context.estimated_tokens}. "
                "Select fewer skills or increase the context budget. Instructions were NOT truncated."
            )

        logger.info(
            f"Skill context assembled successfully: {len(context.loaded_skills)} skills, "
            f"~{context.estimated_tokens} estimated tokens (budget: {max_tokens})."
        )
        return context
