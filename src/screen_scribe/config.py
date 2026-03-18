from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .exceptions import ScreenScribeConfigError

DEFAULT_KVMD_BASE_URL = "https://127.0.0.1"
DEFAULT_KVMD_VERIFY_TLS = False
DEFAULT_OPENAI_MODEL = "gpt-4.1-mini"
DEFAULT_DRY_RUN = True
DEFAULT_MAX_CHARS_PER_RUN = 4000
DEFAULT_MAX_CHARS_PER_PRINT_CALL = 256
DEFAULT_MAX_STEPS = 8
DEFAULT_CONFIDENCE_THRESHOLD = 0.8
DEFAULT_REQUIRE_HIGH_CONFIDENCE = True
DEFAULT_ENABLE_SAVE = False
DEFAULT_MODE = "new-file"
DEFAULT_DEBUG_DIR = Path("debug/screen-scribe")
DEFAULT_TYPING_DELAY_MS = 4
DEFAULT_POST_ACTION_DELAY_MS = 75
DEFAULT_WORDS_PER_MINUTE = 80


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("'").strip('"'))


def _get_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    normalized = raw.strip().lower()
    mapping = {
        "true": True,
        "false": False,
        "1": True,
        "0": False,
        "yes": True,
        "no": False,
        "on": True,
        "off": False,
    }
    if normalized not in mapping:
        raise ScreenScribeConfigError(f"Invalid boolean for {name}: {raw!r}")
    return mapping[normalized]


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ScreenScribeConfigError(f"Invalid integer for {name}: {raw!r}") from exc


def _get_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ScreenScribeConfigError(f"Invalid float for {name}: {raw!r}") from exc


@dataclass(slots=True)
class ScreenScribeSettings:
    kvmd_base_url: str = DEFAULT_KVMD_BASE_URL
    kvmd_username: str | None = None
    kvmd_password: str | None = None
    kvmd_verify_tls: bool = DEFAULT_KVMD_VERIFY_TLS
    kvmd_keymap: str | None = None
    openai_api_key: str | None = None
    openai_model: str = DEFAULT_OPENAI_MODEL
    screen_scribe_dry_run: bool = DEFAULT_DRY_RUN
    screen_scribe_max_chars_per_run: int = DEFAULT_MAX_CHARS_PER_RUN
    screen_scribe_max_chars_per_print_call: int = DEFAULT_MAX_CHARS_PER_PRINT_CALL
    screen_scribe_max_steps: int = DEFAULT_MAX_STEPS
    screen_scribe_confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD
    screen_scribe_require_high_confidence: bool = DEFAULT_REQUIRE_HIGH_CONFIDENCE
    screen_scribe_enable_save: bool = DEFAULT_ENABLE_SAVE
    screen_scribe_default_mode: str = DEFAULT_MODE
    screen_scribe_debug_dir: Path = DEFAULT_DEBUG_DIR
    screen_scribe_typing_delay_ms: int = DEFAULT_TYPING_DELAY_MS
    screen_scribe_post_action_delay_ms: int = DEFAULT_POST_ACTION_DELAY_MS
    screen_scribe_words_per_minute: int = DEFAULT_WORDS_PER_MINUTE

    @classmethod
    def from_env(cls, env_path: Path | None = None) -> "ScreenScribeSettings":
        _load_dotenv(env_path or Path(".env"))
        settings = cls(
            kvmd_base_url=os.getenv("KVMD_BASE_URL", DEFAULT_KVMD_BASE_URL),
            kvmd_username=os.getenv("KVMD_USERNAME"),
            kvmd_password=os.getenv("KVMD_PASSWORD"),
            kvmd_verify_tls=_get_bool("KVMD_VERIFY_TLS", DEFAULT_KVMD_VERIFY_TLS),
            kvmd_keymap=os.getenv("KVMD_KEYMAP"),
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            openai_model=os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL),
            screen_scribe_dry_run=_get_bool("SCREEN_SCRIBE_DRY_RUN", DEFAULT_DRY_RUN),
            screen_scribe_max_chars_per_run=_get_int(
                "SCREEN_SCRIBE_MAX_CHARS_PER_RUN",
                DEFAULT_MAX_CHARS_PER_RUN,
            ),
            screen_scribe_max_chars_per_print_call=_get_int(
                "SCREEN_SCRIBE_MAX_CHARS_PER_PRINT_CALL",
                DEFAULT_MAX_CHARS_PER_PRINT_CALL,
            ),
            screen_scribe_max_steps=_get_int("SCREEN_SCRIBE_MAX_STEPS", DEFAULT_MAX_STEPS),
            screen_scribe_confidence_threshold=_get_float(
                "SCREEN_SCRIBE_CONFIDENCE_THRESHOLD",
                DEFAULT_CONFIDENCE_THRESHOLD,
            ),
            screen_scribe_require_high_confidence=_get_bool(
                "SCREEN_SCRIBE_REQUIRE_HIGH_CONFIDENCE",
                DEFAULT_REQUIRE_HIGH_CONFIDENCE,
            ),
            screen_scribe_enable_save=_get_bool(
                "SCREEN_SCRIBE_ENABLE_SAVE",
                DEFAULT_ENABLE_SAVE,
            ),
            screen_scribe_default_mode=os.getenv(
                "SCREEN_SCRIBE_DEFAULT_MODE",
                DEFAULT_MODE,
            ),
            screen_scribe_debug_dir=Path(
                os.getenv("SCREEN_SCRIBE_DEBUG_DIR", str(DEFAULT_DEBUG_DIR))
            ),
            screen_scribe_typing_delay_ms=_get_int(
                "SCREEN_SCRIBE_TYPING_DELAY_MS",
                DEFAULT_TYPING_DELAY_MS,
            ),
            screen_scribe_post_action_delay_ms=_get_int(
                "SCREEN_SCRIBE_POST_ACTION_DELAY_MS",
                DEFAULT_POST_ACTION_DELAY_MS,
            ),
            screen_scribe_words_per_minute=_get_int(
                "SCREEN_SCRIBE_WORDS_PER_MINUTE",
                DEFAULT_WORDS_PER_MINUTE,
            ),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        if not 0.0 <= self.screen_scribe_confidence_threshold <= 1.0:
            raise ScreenScribeConfigError("SCREEN_SCRIBE_CONFIDENCE_THRESHOLD must be between 0 and 1")
        if self.screen_scribe_max_chars_per_run < 1:
            raise ScreenScribeConfigError("SCREEN_SCRIBE_MAX_CHARS_PER_RUN must be positive")
        if self.screen_scribe_max_chars_per_print_call < 1:
            raise ScreenScribeConfigError("SCREEN_SCRIBE_MAX_CHARS_PER_PRINT_CALL must be positive")
        if self.screen_scribe_max_steps < 1:
            raise ScreenScribeConfigError("SCREEN_SCRIBE_MAX_STEPS must be positive")
        if self.screen_scribe_words_per_minute < 1:
            raise ScreenScribeConfigError("SCREEN_SCRIBE_WORDS_PER_MINUTE must be positive")
        if self.screen_scribe_default_mode not in {"new-file", "blank-area", "replace-selection", "append"}:
            raise ScreenScribeConfigError("SCREEN_SCRIBE_DEFAULT_MODE is invalid")
