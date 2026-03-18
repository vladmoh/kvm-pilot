from dataclasses import dataclass


@dataclass(slots=True)
class SnapshotMonitor:
    """Reserved for a later phase."""

    def start(self) -> None:
        raise NotImplementedError("Snapshot monitoring is not part of Phase 1")
