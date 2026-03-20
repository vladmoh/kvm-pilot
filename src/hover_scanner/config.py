from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from .exceptions import HoverScannerConfigError

DEFAULT_KVMD_BASE_URL = "https://127.0.0.1"
DEFAULT_VERIFY_TLS = False
DEFAULT_TIMEOUT = 10.0
DEFAULT_STEP_SIZE = 50
DEFAULT_EDGE_MARGIN = 12
DEFAULT_HOVER_SETTLE_MS = 3000
DEFAULT_MOVEMENT_STEPS = 10
DEFAULT_MOVEMENT_STEP_DELAY_MS = 18
DEFAULT_MOVEMENT_JITTER_PX = 4
DEFAULT_CURSOR_MASK_RADIUS = 18
DEFAULT_PIXEL_DIFF_THRESHOLD = 32
DEFAULT_MIN_CHANGED_PIXELS = 250
DEFAULT_DISCOVERIES_DIR = Path("discoveries")
DEFAULT_MAX_POINTS = 10
DEFAULT_COVERAGE_RATIO = 1.0
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8766
DEFAULT_SETTINGS_PATH = Path("/etc/kvmd/user/hover-scanner-settings.json")
DEFAULT_PID_PATH = Path("/run/hover-scanner-controller.pid")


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
        raise HoverScannerConfigError(f"Invalid boolean for {name}: {raw!r}")
    return mapping[normalized]


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise HoverScannerConfigError(f"Invalid integer for {name}: {raw!r}") from exc


def _get_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise HoverScannerConfigError(f"Invalid float for {name}: {raw!r}") from exc


@dataclass(slots=True)
class HoverScannerSettings:
    kvmd_base_url: str = DEFAULT_KVMD_BASE_URL
    kvmd_username: str | None = None
    kvmd_password: str | None = None
    kvmd_token: str | None = None
    kvmd_verify_tls: bool = DEFAULT_VERIFY_TLS
    kvmd_timeout: float = DEFAULT_TIMEOUT
    step_size: int = DEFAULT_STEP_SIZE
    edge_margin_px: int = DEFAULT_EDGE_MARGIN
    hover_settle_ms: int = DEFAULT_HOVER_SETTLE_MS
    movement_steps: int = DEFAULT_MOVEMENT_STEPS
    movement_step_delay_ms: int = DEFAULT_MOVEMENT_STEP_DELAY_MS
    movement_jitter_px: int = DEFAULT_MOVEMENT_JITTER_PX
    cursor_mask_radius_px: int = DEFAULT_CURSOR_MASK_RADIUS
    pixel_diff_threshold: int = DEFAULT_PIXEL_DIFF_THRESHOLD
    min_changed_pixels: int = DEFAULT_MIN_CHANGED_PIXELS
    max_points: int = DEFAULT_MAX_POINTS
    coverage_ratio: float = DEFAULT_COVERAGE_RATIO
    discoveries_dir: Path = DEFAULT_DISCOVERIES_DIR
    random_seed: int | None = None

    @classmethod
    def from_env(cls) -> "HoverScannerSettings":
        settings = cls(
            kvmd_base_url=os.getenv("KVMD_BASE_URL", DEFAULT_KVMD_BASE_URL),
            kvmd_username=os.getenv("KVMD_USERNAME"),
            kvmd_password=os.getenv("KVMD_PASSWORD"),
            kvmd_token=os.getenv("KVMD_TOKEN"),
            kvmd_verify_tls=_get_bool("KVMD_VERIFY_TLS", DEFAULT_VERIFY_TLS),
            kvmd_timeout=_get_float("KVMD_TIMEOUT", DEFAULT_TIMEOUT),
            step_size=_get_int("HOVER_SCANNER_STEP_SIZE", DEFAULT_STEP_SIZE),
            edge_margin_px=_get_int("HOVER_SCANNER_EDGE_MARGIN_PX", DEFAULT_EDGE_MARGIN),
            hover_settle_ms=_get_int("HOVER_SCANNER_HOVER_SETTLE_MS", DEFAULT_HOVER_SETTLE_MS),
            movement_steps=_get_int("HOVER_SCANNER_MOVEMENT_STEPS", DEFAULT_MOVEMENT_STEPS),
            movement_step_delay_ms=_get_int("HOVER_SCANNER_MOVEMENT_STEP_DELAY_MS", DEFAULT_MOVEMENT_STEP_DELAY_MS),
            movement_jitter_px=_get_int("HOVER_SCANNER_MOVEMENT_JITTER_PX", DEFAULT_MOVEMENT_JITTER_PX),
            cursor_mask_radius_px=_get_int("HOVER_SCANNER_CURSOR_MASK_RADIUS_PX", DEFAULT_CURSOR_MASK_RADIUS),
            pixel_diff_threshold=_get_int("HOVER_SCANNER_PIXEL_DIFF_THRESHOLD", DEFAULT_PIXEL_DIFF_THRESHOLD),
            min_changed_pixels=_get_int("HOVER_SCANNER_MIN_CHANGED_PIXELS", DEFAULT_MIN_CHANGED_PIXELS),
            max_points=_get_int("HOVER_SCANNER_MAX_POINTS", DEFAULT_MAX_POINTS),
            coverage_ratio=_get_float("HOVER_SCANNER_COVERAGE_RATIO", DEFAULT_COVERAGE_RATIO),
            discoveries_dir=Path(os.getenv("HOVER_SCANNER_DISCOVERIES_DIR", str(DEFAULT_DISCOVERIES_DIR))),
            random_seed=_get_int("HOVER_SCANNER_RANDOM_SEED", 0) or None,
        )
        settings.validate()
        return settings

    @classmethod
    def from_dict(cls, payload: dict[str, object]) -> "HoverScannerSettings":
        data = asdict(cls.from_env())
        for key, value in payload.items():
            if key not in data:
                continue
            if key == "discoveries_dir" and value is not None:
                data[key] = Path(str(value))
            else:
                data[key] = value
        settings = cls(**data)
        settings.validate()
        return settings

    def to_public_dict(self) -> dict[str, object]:
        return {
            "step_size": self.step_size,
            "edge_margin_px": self.edge_margin_px,
            "hover_settle_ms": self.hover_settle_ms,
            "movement_steps": self.movement_steps,
            "movement_step_delay_ms": self.movement_step_delay_ms,
            "movement_jitter_px": self.movement_jitter_px,
            "cursor_mask_radius_px": self.cursor_mask_radius_px,
            "pixel_diff_threshold": self.pixel_diff_threshold,
            "min_changed_pixels": self.min_changed_pixels,
            "max_points": self.max_points,
            "coverage_ratio": self.coverage_ratio,
        }

    def validate(self) -> None:
        if self.step_size < 1:
            raise HoverScannerConfigError("step_size must be positive")
        if self.edge_margin_px < 0:
            raise HoverScannerConfigError("edge_margin_px must be non-negative")
        if self.hover_settle_ms < 0:
            raise HoverScannerConfigError("hover_settle_ms must be non-negative")
        if self.movement_steps < 1:
            raise HoverScannerConfigError("movement_steps must be positive")
        if self.movement_step_delay_ms < 0:
            raise HoverScannerConfigError("movement_step_delay_ms must be non-negative")
        if self.cursor_mask_radius_px < 0:
            raise HoverScannerConfigError("cursor_mask_radius_px must be non-negative")
        if not 0 <= self.pixel_diff_threshold <= 255:
            raise HoverScannerConfigError("pixel_diff_threshold must be in 0..255")
        if self.min_changed_pixels < 1:
            raise HoverScannerConfigError("min_changed_pixels must be positive")
        if self.max_points < 0:
            raise HoverScannerConfigError("max_points must be non-negative")
        if not 0 < self.coverage_ratio <= 1:
            raise HoverScannerConfigError("coverage_ratio must be in (0, 1]")


def load_settings_file(path: Path) -> dict[str, object]:
    if not path.exists():
        return {}
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise HoverScannerConfigError("Settings file must contain a JSON object")
    return data


def save_settings_file(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
