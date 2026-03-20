from __future__ import annotations

import logging
import random
import time
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from struct import unpack
from typing import Callable

from PIL import Image

from .config import HoverScannerSettings
from .exceptions import HoverScannerClientError
from .image_diff import compare_frames
from .models import DiscoveryRecord, HoverPoint, ScanSummary, ScreenGeometry, SnapshotFrame

LOGGER = logging.getLogger(__name__)
_HID_ABS_MIN = -32767
_HID_ABS_MAX = 32767
_HID_ABS_RANGE = _HID_ABS_MAX - _HID_ABS_MIN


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
    try:
        with Image.open(BytesIO(image_bytes)) as image:
            return image.size
    except Exception:
        pass
    return None, None


class HoverDiscoveryScanner:
    def __init__(
        self,
        kvmd_client: any,
        settings: HoverScannerSettings,
        *,
        sleep_func: Callable[[float], None] = time.sleep,
        random_seed: int | None = None,
    ) -> None:
        self.kvmd_client = kvmd_client
        self.settings = settings
        self.sleep_func = sleep_func
        self.random = random.Random(settings.random_seed if random_seed is None else random_seed)

    def resolve_geometry(self) -> ScreenGeometry:
        for payload in (self.kvmd_client.get_streamer_state(), self.kvmd_client.get_info()):
            found = self._find_candidate_dimensions(payload)
            if found:
                return ScreenGeometry(*found)
        snapshot = self.capture_snapshot()
        return ScreenGeometry(snapshot.width, snapshot.height)

    def ensure_absolute_mouse_mode(self) -> None:
        hid_state = self.kvmd_client.get_hid_state()
        mouse = hid_state.get("result", {}).get("mouse") if isinstance(hid_state, dict) else None
        if not isinstance(mouse, dict):
            raise HoverScannerClientError("KVMD HID state did not include mouse details")
        if not mouse.get("absolute"):
            active_output = mouse.get("outputs", {}).get("active", "")
            raise HoverScannerClientError(
                f"Hover scanner requires absolute mouse mode, but KVMD reports absolute=false (active output={active_output!r})"
            )

    @staticmethod
    def _find_candidate_dimensions(payload: object) -> tuple[int, int] | None:
        if isinstance(payload, dict):
            for width_key in ("width", "video_width", "frame_width"):
                for height_key in ("height", "video_height", "frame_height"):
                    width = payload.get(width_key)
                    height = payload.get(height_key)
                    if isinstance(width, int) and isinstance(height, int) and width > 0 and height > 0:
                        return width, height
            for value in payload.values():
                found = HoverDiscoveryScanner._find_candidate_dimensions(value)
                if found:
                    return found
        if isinstance(payload, list):
            for item in payload:
                found = HoverDiscoveryScanner._find_candidate_dimensions(item)
                if found:
                    return found
        return None

    def capture_snapshot(self) -> SnapshotFrame:
        image_bytes, mime_type = self.kvmd_client.capture_snapshot()
        width, height = _detect_dimensions(image_bytes)
        if width is None or height is None:
            raise RuntimeError("Unable to determine snapshot dimensions")
        return SnapshotFrame(
            image_bytes=image_bytes,
            mime_type=mime_type,
            width=width,
            height=height,
            captured_at=datetime.now(timezone.utc),
        )

    def generate_grid(self, geometry: ScreenGeometry) -> list[HoverPoint]:
        matrix = self._build_point_matrix(geometry)
        points = self._randomize_matrix_points(matrix)
        if self.settings.coverage_ratio < 1.0 and points:
            coverage_count = max(1, round(len(points) * self.settings.coverage_ratio))
            points = points[:coverage_count]
        if self.settings.max_points:
            points = points[: self.settings.max_points]
        return points

    def _build_point_matrix(self, geometry: ScreenGeometry) -> list[list[HoverPoint]]:
        matrix: list[list[HoverPoint]] = []
        min_x = self.settings.edge_margin_px
        min_y = self.settings.edge_margin_px
        max_x = max(min_x, geometry.width - 1 - self.settings.edge_margin_px)
        max_y = max(min_y, geometry.height - 1 - self.settings.edge_margin_px)
        for y in range(min_y, max_y + 1, self.settings.step_size):
            row: list[HoverPoint] = []
            for x in range(min_x, max_x + 1, self.settings.step_size):
                row.append(self._jitter_point(HoverPoint(x=x, y=y), geometry))
            matrix.append(row)
        return matrix

    def _randomize_matrix_points(self, matrix: list[list[HoverPoint]]) -> list[HoverPoint]:
        rows = [list(row) for row in matrix if row]
        for row in rows:
            self.random.shuffle(row)

        points: list[HoverPoint] = []
        available_rows = list(range(len(rows)))
        while available_rows:
            self.random.shuffle(available_rows)
            next_available_rows: list[int] = []
            for row_index in available_rows:
                row = rows[row_index]
                if row:
                    points.append(row.pop())
                if row:
                    next_available_rows.append(row_index)
            available_rows = next_available_rows
        return points

    def _jitter_point(self, point: HoverPoint, geometry: ScreenGeometry) -> HoverPoint:
        jitter = self.settings.movement_jitter_px
        if jitter <= 0:
            return point
        return HoverPoint(
            x=min(max(point.x + self.random.randint(-jitter, jitter), 0), geometry.width - 1),
            y=min(max(point.y + self.random.randint(-jitter, jitter), 0), geometry.height - 1),
        )

    def _to_kvmd_coordinates(self, point: HoverPoint, geometry: ScreenGeometry) -> tuple[int, int]:
        return (
            self._scale_axis(point.x, geometry.width),
            self._scale_axis(point.y, geometry.height),
        )

    @staticmethod
    def _scale_axis(pixel: int, size: int) -> int:
        if size <= 1:
            return 0
        clamped = min(max(pixel, 0), size - 1)
        normalized = clamped / (size - 1)
        return round(_HID_ABS_MIN + (normalized * _HID_ABS_RANGE))

    def move_mouse_smoothly(
        self,
        current: HoverPoint,
        target: HoverPoint,
        geometry: ScreenGeometry,
        *,
        stop_requested: Callable[[], bool] | None = None,
    ) -> bool:
        steps = max(1, self.settings.movement_steps)
        control = self._curve_control_point(current, target, geometry)
        for step in range(1, steps + 1):
            if stop_requested and stop_requested():
                return False
            t = step / steps
            eased = 3 * t * t - 2 * t * t * t
            x = round(self._quadratic_bezier(current.x, control.x, target.x, eased))
            y = round(self._quadratic_bezier(current.y, control.y, target.y, eased))
            to_x, to_y = self._to_kvmd_coordinates(HoverPoint(x=x, y=y), geometry)
            self.kvmd_client.send_mouse_move(to_x=to_x, to_y=to_y)
            if not self._sleep_with_stop(self.settings.movement_step_delay_ms / 1000.0, stop_requested):
                return False
        return True

    def _curve_control_point(self, current: HoverPoint, target: HoverPoint, geometry: ScreenGeometry) -> HoverPoint:
        midpoint_x = (current.x + target.x) / 2
        midpoint_y = (current.y + target.y) / 2
        delta_x = target.x - current.x
        delta_y = target.y - current.y
        distance = max(1.0, (delta_x * delta_x + delta_y * delta_y) ** 0.5)
        perp_x = -delta_y / distance
        perp_y = delta_x / distance
        curve_strength = min(max(distance * 0.18, 12.0), 96.0)
        curve_offset = curve_strength * (0.6 + (self.random.random() * 0.8))
        if self.random.random() < 0.5:
            curve_offset *= -1
        control_x = round(midpoint_x + (perp_x * curve_offset))
        control_y = round(midpoint_y + (perp_y * curve_offset))
        return HoverPoint(
            x=min(max(control_x, 0), geometry.width - 1),
            y=min(max(control_y, 0), geometry.height - 1),
        )

    @staticmethod
    def _quadratic_bezier(start: float, control: float, end: float, t: float) -> float:
        inverse = 1.0 - t
        return (inverse * inverse * start) + (2.0 * inverse * t * control) + (t * t * end)

    def move_mouse_to_point(
        self,
        target: HoverPoint,
        geometry: ScreenGeometry,
        *,
        stop_requested: Callable[[], bool] | None = None,
    ) -> bool:
        if stop_requested and stop_requested():
            return False
        to_x, to_y = self._to_kvmd_coordinates(target, geometry)
        self.kvmd_client.send_mouse_move(to_x=to_x, to_y=to_y)
        return self._sleep_with_stop(self.settings.movement_step_delay_ms / 1000.0, stop_requested)

    def _sleep_with_stop(self, seconds: float, stop_requested: Callable[[], bool] | None) -> bool:
        deadline = time.time() + max(0.0, seconds)
        while time.time() < deadline:
            if stop_requested and stop_requested():
                return False
            self.sleep_func(min(0.05, deadline - time.time()))
        return not (stop_requested and stop_requested())

    def run_scan(
        self,
        *,
        stop_requested: Callable[[], bool] | None = None,
        progress_callback: Callable[[dict[str, object]], None] | None = None,
    ) -> ScanSummary:
        self.ensure_absolute_mouse_mode()
        geometry = self.resolve_geometry()
        points = self.generate_grid(geometry)
        baseline = self.capture_snapshot()
        discoveries: list[DiscoveryRecord] = []
        previous_point: HoverPoint | None = None

        for index, point in enumerate(points, start=1):
            if stop_requested and stop_requested():
                return ScanSummary(geometry=geometry, points_scanned=index - 1, discoveries=discoveries, stopped=True)
            if previous_point is None:
                if not self.move_mouse_to_point(point, geometry, stop_requested=stop_requested):
                    return ScanSummary(geometry=geometry, points_scanned=index - 1, discoveries=discoveries, stopped=True)
            else:
                if not self.move_mouse_smoothly(previous_point, point, geometry, stop_requested=stop_requested):
                    return ScanSummary(geometry=geometry, points_scanned=index - 1, discoveries=discoveries, stopped=True)
            if not self._sleep_with_stop(self.settings.hover_settle_ms / 1000.0, stop_requested):
                return ScanSummary(geometry=geometry, points_scanned=index - 1, discoveries=discoveries, stopped=True)
            current = self.capture_snapshot()
            diff = compare_frames(
                baseline.image_bytes,
                current.image_bytes,
                mask_points=[point] if previous_point is None else [previous_point, point],
                mask_radius_px=self.settings.cursor_mask_radius_px,
                pixel_diff_threshold=self.settings.pixel_diff_threshold,
                min_changed_pixels=self.settings.min_changed_pixels,
            )
            if progress_callback:
                progress_callback(
                    {
                        "index": index,
                        "total": len(points),
                        "point": {"x": point.x, "y": point.y},
                        "changed_pixels": diff.changed_pixels,
                        "significant": diff.significant,
                    }
                )
            if diff.significant:
                discoveries.append(self._save_discovery(point, current, diff))
                LOGGER.info("hover_discovery x=%s y=%s changed_pixels=%s", point.x, point.y, diff.changed_pixels)
            baseline = current
            previous_point = point

        return ScanSummary(geometry=geometry, points_scanned=len(points), discoveries=discoveries, stopped=False)

    def _save_discovery(self, point: HoverPoint, frame: SnapshotFrame, diff: any) -> DiscoveryRecord:
        timestamp = datetime.now(timezone.utc)
        self.settings.discoveries_dir.mkdir(parents=True, exist_ok=True)
        stamp = timestamp.strftime("%Y%m%dT%H%M%SZ")
        base_name = f"{stamp}_x{point.x}_y{point.y}"
        extension = ".jpg" if "jpeg" in frame.mime_type else ".png"
        snapshot_path = self.settings.discoveries_dir / f"{base_name}{extension}"
        diff_path = self.settings.discoveries_dir / f"{base_name}_diff.png"
        snapshot_path.write_bytes(frame.image_bytes)
        diff_path.write_bytes(diff.diff_image_bytes)
        return DiscoveryRecord(
            point=point,
            changed_pixels=diff.changed_pixels,
            change_ratio=diff.change_ratio,
            snapshot_path=snapshot_path,
            diff_path=diff_path,
            discovered_at=timestamp,
        )
