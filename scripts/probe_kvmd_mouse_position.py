from __future__ import annotations

import argparse
import json
import os
import time
from io import BytesIO
from pathlib import Path

import requests
import urllib3
from PIL import Image, ImageChops


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Probe PiKVM absolute mouse movement by diffing snapshots.")
    parser.add_argument("--base-url", default=os.getenv("KVMD_BASE_URL", "https://127.0.0.1"))
    parser.add_argument("--username", default=os.getenv("KVMD_USERNAME", "admin"))
    parser.add_argument("--password", default=os.getenv("KVMD_PASSWORD"))
    parser.add_argument("--verify-tls", action="store_true", default=False)
    parser.add_argument("--to-x", type=int, required=True)
    parser.add_argument("--to-y", type=int, required=True)
    parser.add_argument("--settle-ms", type=int, default=1500)
    parser.add_argument("--pixel-threshold", type=int, default=24)
    parser.add_argument("--output-dir", type=Path, default=Path("debug/mouse-probe"))
    return parser


def load_rgb(image_bytes: bytes) -> Image.Image:
    return Image.open(BytesIO(image_bytes)).convert("RGB")


def fetch_snapshot(session: requests.Session, base_url: str, verify_tls: bool) -> bytes:
    response = session.get(f"{base_url.rstrip('/')}/api/streamer/snapshot", verify=verify_tls, timeout=20)
    response.raise_for_status()
    return response.content


def send_mouse_move(session: requests.Session, base_url: str, verify_tls: bool, to_x: int, to_y: int) -> None:
    response = session.post(
        f"{base_url.rstrip('/')}/api/hid/events/send_mouse_move",
        params={"to_x": str(to_x), "to_y": str(to_y)},
        verify=verify_tls,
        timeout=20,
    )
    response.raise_for_status()


def locate_diff(before_bytes: bytes, after_bytes: bytes, pixel_threshold: int) -> dict[str, object]:
    before = load_rgb(before_bytes)
    after = load_rgb(after_bytes)
    diff = ImageChops.difference(before, after).convert("L")
    binary = diff.point(lambda value: 255 if value >= pixel_threshold else 0)
    bbox = binary.getbbox()
    if bbox is None:
        return {"detected": False, "bbox": None, "center": None, "changed_pixels": 0, "binary": binary}

    histogram = binary.histogram()
    changed_pixels = histogram[255] if len(histogram) > 255 else 0
    left, top, right, bottom = bbox
    center_x = (left + right - 1) / 2.0
    center_y = (top + bottom - 1) / 2.0
    return {
        "detected": True,
        "bbox": [left, top, right, bottom],
        "center": [center_x, center_y],
        "changed_pixels": changed_pixels,
        "binary": binary,
    }


def main() -> int:
    args = build_parser().parse_args()
    if not args.password:
        raise SystemExit("KVMD_PASSWORD or --password is required")

    if not args.verify_tls:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    session = requests.Session()
    session.auth = (args.username, args.password)

    args.output_dir.mkdir(parents=True, exist_ok=True)

    before = fetch_snapshot(session, args.base_url, args.verify_tls)
    send_mouse_move(session, args.base_url, args.verify_tls, args.to_x, args.to_y)
    time.sleep(args.settle_ms / 1000.0)
    after = fetch_snapshot(session, args.base_url, args.verify_tls)

    result = locate_diff(before, after, args.pixel_threshold)

    before_path = args.output_dir / "before.jpg"
    after_path = args.output_dir / "after.jpg"
    diff_path = args.output_dir / "diff.png"
    before_path.write_bytes(before)
    after_path.write_bytes(after)
    result["binary"].save(diff_path, format="PNG")
    del result["binary"]

    print(
        json.dumps(
            {
                "requested_move": {"to_x": args.to_x, "to_y": args.to_y},
                "settle_ms": args.settle_ms,
                "pixel_threshold": args.pixel_threshold,
                "result": result,
                "artifacts": {
                    "before": str(before_path),
                    "after": str(after_path),
                    "diff": str(diff_path),
                },
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
