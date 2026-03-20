from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageChops, ImageDraw

from .exceptions import HoverScannerDiffError
from .models import DiffResult, HoverPoint


def _load_rgb(image_bytes: bytes) -> Image.Image:
    try:
        return Image.open(BytesIO(image_bytes)).convert("RGB")
    except Exception as exc:  # pragma: no cover
        raise HoverScannerDiffError("Failed to load image bytes for diffing") from exc


def compare_frames(
    baseline_bytes: bytes,
    current_bytes: bytes,
    *,
    mask_points: list[HoverPoint],
    mask_radius_px: int,
    pixel_diff_threshold: int,
    min_changed_pixels: int,
) -> DiffResult:
    baseline = _load_rgb(baseline_bytes)
    current = _load_rgb(current_bytes)
    if baseline.size != current.size:
        raise HoverScannerDiffError("Baseline and current images must have the same dimensions")

    diff = ImageChops.difference(baseline, current).convert("L")
    if mask_radius_px > 0:
        draw = ImageDraw.Draw(diff)
        for point in mask_points:
            draw.ellipse(
                (
                    point.x - mask_radius_px,
                    point.y - mask_radius_px,
                    point.x + mask_radius_px,
                    point.y + mask_radius_px,
                ),
                fill=0,
            )

    binary = diff.point(lambda value: 255 if value >= pixel_diff_threshold else 0)
    histogram = binary.histogram()
    changed_pixels = histogram[255] if len(histogram) > 255 else 0
    total_pixels = baseline.size[0] * baseline.size[1]
    output = BytesIO()
    binary.save(output, format="PNG")
    return DiffResult(
        significant=changed_pixels >= min_changed_pixels,
        changed_pixels=changed_pixels,
        change_ratio=(changed_pixels / total_pixels) if total_pixels else 0.0,
        diff_image_bytes=output.getvalue(),
    )
