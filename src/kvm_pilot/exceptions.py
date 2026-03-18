class KvmPilotError(Exception):
    """Base exception for kvm-pilot."""


class ConfigurationError(KvmPilotError):
    """Raised when configuration is invalid."""


class KVMDRequestError(KvmPilotError):
    """Raised when a KVMD request fails."""


class MacroValidationError(KvmPilotError):
    """Raised when a macro file cannot be parsed or validated."""


class HidUnavailableError(KvmPilotError):
    """Raised when HID endpoints are not ready for mouse actions."""


class TemplateRenderError(KvmPilotError):
    """Raised when a template file cannot be loaded or rendered."""
