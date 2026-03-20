from __future__ import annotations

from io import BytesIO

from PIL import Image

from hover_scanner.image_diff import compare_frames
from hover_scanner.models import HoverPoint


def _png_bytes(color: tuple[int, int, int]) -> bytes:
    image = Image.new("RGB", (20, 20), color)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_compare_frames_masks_cursor_region():
    baseline = Image.new("RGB", (20, 20), (0, 0, 0))
    current = Image.new("RGB", (20, 20), (0, 0, 0))
    current.putpixel((10, 10), (255, 255, 255))
    baseline_bytes = BytesIO()
    current_bytes = BytesIO()
    baseline.save(baseline_bytes, format="PNG")
    current.save(current_bytes, format="PNG")

    result = compare_frames(
        baseline_bytes.getvalue(),
        current_bytes.getvalue(),
        mask_points=[HoverPoint(10, 10)],
        mask_radius_px=3,
        pixel_diff_threshold=1,
        min_changed_pixels=1,
    )

    assert result.significant is False
    assert result.changed_pixels == 0


def test_compare_frames_detects_significant_change():
    baseline = _png_bytes((0, 0, 0))
    current = Image.new("RGB", (20, 20), (0, 0, 0))
    for x in range(5):
        for y in range(5):
            current.putpixel((x, y), (255, 255, 255))
    output = BytesIO()
    current.save(output, format="PNG")

    result = compare_frames(
        baseline,
        output.getvalue(),
        mask_points=[],
        mask_radius_px=0,
        pixel_diff_threshold=1,
        min_changed_pixels=10,
    )

    assert result.significant is True
    assert result.changed_pixels >= 25
