from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass(slots=True)
class ScreenGeometry:
    width: int
    height: int


@dataclass(slots=True)
class HoverPoint:
    x: int
    y: int


@dataclass(slots=True)
class SnapshotFrame:
    image_bytes: bytes
    mime_type: str
    width: int
    height: int
    captured_at: datetime


@dataclass(slots=True)
class DiffResult:
    significant: bool
    changed_pixels: int
    change_ratio: float
    diff_image_bytes: bytes


@dataclass(slots=True)
class DiscoveryRecord:
    point: HoverPoint
    changed_pixels: int
    change_ratio: float
    snapshot_path: Path
    diff_path: Path
    discovered_at: datetime


@dataclass(slots=True)
class ScanSummary:
    geometry: ScreenGeometry
    points_scanned: int
    discoveries: list[DiscoveryRecord] = field(default_factory=list)
    stopped: bool = False
