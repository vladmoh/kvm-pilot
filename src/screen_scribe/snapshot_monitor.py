from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from struct import unpack

from .exceptions import SnapshotError
from .models import SnapshotResult


def _detect_dimensions(image_bytes: bytes) -> tuple[int | None, int | None]:
    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n") and len(image_bytes) >= 24:
        width, height = unpack(">II", image_bytes[16:24])
        return width, height
    if image_bytes.startswith(b"\xff\xd8"):
        index = 2
        while index + 9 < len(image_bytes):
            if image_bytes[index] != 0xFF:
                index += 1
                continue
            marker = image_bytes[index + 1]
            if marker in {0xC0, 0xC1, 0xC2, 0xC3}:
                height, width = unpack(">HH", image_bytes[index + 5:index + 9])
                return width, height
            if index + 4 >= len(image_bytes):
                break
            segment_length = unpack(">H", image_bytes[index + 2:index + 4])[0]
            index += segment_length + 2
    return None, None


@dataclass(slots=True)
class SnapshotMonitor:
    kvmd_client: any
    debug_dir: Path

    def capture(self, save_debug: bool = False) -> SnapshotResult:
        image_bytes, mime_type = self.kvmd_client.capture_snapshot()
        if not image_bytes:
            raise SnapshotError("Snapshot response was empty")
        sha256 = hashlib.sha256(image_bytes).hexdigest()
        width, height = _detect_dimensions(image_bytes)
        saved_path: str | None = None
        if save_debug:
            self.debug_dir.mkdir(parents=True, exist_ok=True)
            extension = ".jpg" if "jpeg" in mime_type else ".png"
            output_path = self.debug_dir / f"{sha256}{extension}"
            output_path.write_bytes(image_bytes)
            saved_path = str(output_path)
        return SnapshotResult(
            timestamp=datetime.now(timezone.utc),
            image_bytes=image_bytes,
            mime_type=mime_type,
            sha256=sha256,
            width=width,
            height=height,
            saved_path=saved_path,
        )
