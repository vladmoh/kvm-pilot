from __future__ import annotations


class HoverScannerError(Exception):
    """Base exception for hover scanner failures."""


class HoverScannerConfigError(HoverScannerError):
    """Raised when configuration is invalid."""


class HoverScannerClientError(HoverScannerError):
    """Raised when KVMD API requests fail."""


class HoverScannerDiffError(HoverScannerError):
    """Raised when image diffing fails."""

