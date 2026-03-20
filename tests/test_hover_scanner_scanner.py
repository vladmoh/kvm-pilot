from __future__ import annotations

from io import BytesIO

from PIL import Image

from hover_scanner.config import HoverScannerSettings
from hover_scanner.models import HoverPoint, ScreenGeometry
from hover_scanner.scanner import HoverDiscoveryScanner


class FakeClient:
    def __init__(self) -> None:
        self.moves: list[tuple[int, int]] = []

    def get_streamer_state(self):
        return {"width": 200, "height": 100}

    def get_info(self):
        return {}

    def capture_snapshot(self):
        image = Image.new("RGB", (200, 100), (0, 0, 0))
        output = BytesIO()
        image.save(output, format="PNG")
        return output.getvalue(), "image/png"

    def get_hid_state(self):
        return {"result": {"mouse": {"absolute": True, "online": True, "outputs": {"active": "usb", "available": ["usb", "usb_rel"]}}}}

    def send_mouse_move(self, to_x: int, to_y: int):
        self.moves.append((to_x, to_y))
        return {}


def test_generate_grid_respects_step_and_margin():
    scanner = HoverDiscoveryScanner(
        FakeClient(),
        HoverScannerSettings(step_size=50, edge_margin_px=10, max_points=0),
        sleep_func=lambda _: None,
        random_seed=0,
    )

    points = scanner.generate_grid(ScreenGeometry(width=200, height=100))

    assert points[0].x >= 0
    assert points[0].y >= 0
    assert len(points) >= 6


def test_generate_grid_randomizes_order_without_losing_points():
    scanner = HoverDiscoveryScanner(
        FakeClient(),
        HoverScannerSettings(step_size=50, edge_margin_px=10, max_points=0, movement_jitter_px=0),
        sleep_func=lambda _: None,
        random_seed=7,
    )

    points = scanner.generate_grid(ScreenGeometry(width=200, height=100))

    assert len(points) == len({(point.x, point.y) for point in points})
    assert points != sorted(points, key=lambda point: (point.y, point.x))


def test_generate_grid_applies_coverage_ratio_before_max_points():
    scanner = HoverDiscoveryScanner(
        FakeClient(),
        HoverScannerSettings(step_size=50, edge_margin_px=10, max_points=0, movement_jitter_px=0, coverage_ratio=0.5),
        sleep_func=lambda _: None,
        random_seed=7,
    )

    points = scanner.generate_grid(ScreenGeometry(width=200, height=100))

    assert len(points) == 4


def test_move_mouse_smoothly_emits_multiple_steps():
    client = FakeClient()
    scanner = HoverDiscoveryScanner(
        client,
        HoverScannerSettings(movement_steps=4, movement_step_delay_ms=0, movement_jitter_px=0),
        sleep_func=lambda _: None,
        random_seed=0,
    )

    scanner.move_mouse_smoothly(HoverPoint(100, 50), HoverPoint(150, 60), ScreenGeometry(width=200, height=100))

    assert len(client.moves) == 4
    assert client.moves[-1] == (16630, 6951)
    assert len(set(client.moves)) == 4
    assert client.moves[0][1] != client.moves[-1][1]


def test_to_kvmd_coordinates_uses_full_absolute_hid_range():
    scanner = HoverDiscoveryScanner(
        FakeClient(),
        HoverScannerSettings(),
        sleep_func=lambda _: None,
    )
    geometry = ScreenGeometry(width=1920, height=1080)

    assert scanner._to_kvmd_coordinates(HoverPoint(0, 0), geometry) == (-32767, -32767)
    assert scanner._to_kvmd_coordinates(HoverPoint(1919, 1079), geometry) == (32767, 32767)
    assert scanner._to_kvmd_coordinates(HoverPoint(959, 539), geometry) == (-17, -30)
