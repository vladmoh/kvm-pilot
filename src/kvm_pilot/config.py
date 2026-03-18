from __future__ import annotations

import os
from dataclasses import dataclass

from .exceptions import ConfigurationError

DEFAULT_KVMD_BASE_URL = "http://127.0.0.1"
DEFAULT_KVMD_VERIFY_SSL = True
DEFAULT_KVMD_TIMEOUT = 10.0
DEFAULT_CHARS_PER_MINUTE = 320
DEFAULT_RANDOM_DELAY_RATIO = 0.2
DEFAULT_SPACE_PAUSE_MULTIPLIER = 2.0
DEFAULT_PUNCTUATION_PAUSE_MULTIPLIER = 2.5

_BOOL_VALUES = {
    "1": True,
    "0": False,
    "true": True,
    "false": False,
    "yes": True,
    "no": False,
    "on": True,
    "off": False,
}

def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    normalized = value.strip().lower()
    try:
        return _BOOL_VALUES[normalized]
    except KeyError as exc:
        raise ConfigurationError(f"Invalid boolean value: {value!r}") from exc


def _as_float(value: str | None, default: float) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except ValueError as exc:
        raise ConfigurationError(f"Invalid float value: {value!r}") from exc


@dataclass(slots=True)
class Settings:
    kvmd_base_url: str = DEFAULT_KVMD_BASE_URL
    kvmd_username: str | None = None
    kvmd_password: str | None = None
    kvmd_verify_ssl: bool = DEFAULT_KVMD_VERIFY_SSL
    kvmd_timeout: float = DEFAULT_KVMD_TIMEOUT
    chars_per_minute: int = DEFAULT_CHARS_PER_MINUTE
    random_delay_ratio: float = DEFAULT_RANDOM_DELAY_RATIO
    space_pause_multiplier: float = DEFAULT_SPACE_PAUSE_MULTIPLIER
    punctuation_pause_multiplier: float = DEFAULT_PUNCTUATION_PAUSE_MULTIPLIER

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            kvmd_base_url=os.getenv("KVMD_BASE_URL", DEFAULT_KVMD_BASE_URL),
            kvmd_username=os.getenv("KVMD_USERNAME"),
            kvmd_password=os.getenv("KVMD_PASSWORD"),
            kvmd_verify_ssl=_as_bool(os.getenv("KVMD_VERIFY_SSL"), DEFAULT_KVMD_VERIFY_SSL),
            kvmd_timeout=_as_float(os.getenv("KVMD_TIMEOUT"), DEFAULT_KVMD_TIMEOUT),
        )
