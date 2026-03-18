from dataclasses import dataclass


@dataclass(slots=True)
class AIPlanner:
    """Reserved for a later phase."""

    def plan(self, goal: str) -> None:
        raise NotImplementedError("AI planning is not part of Phase 1")
