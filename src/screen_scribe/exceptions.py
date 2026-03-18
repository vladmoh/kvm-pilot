class ScreenScribeError(Exception):
    """Base exception for screen-scribe."""


class ScreenScribeConfigError(ScreenScribeError):
    """Raised when configuration is invalid."""


class KVMDClientError(ScreenScribeError):
    """Raised when a KVMD request fails."""


class SnapshotError(ScreenScribeError):
    """Raised when snapshot capture fails."""


class AnalyzerError(ScreenScribeError):
    """Raised when model analysis fails."""


class PlannerError(ScreenScribeError):
    """Raised when a workflow plan cannot be produced."""


class ExecutionError(ScreenScribeError):
    """Raised when workflow execution fails."""
