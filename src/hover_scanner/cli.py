from __future__ import annotations

import argparse
import json
import logging

from .config import HoverScannerSettings
from .control_server import main as control_server_main
from .kvmd_client import HoverScannerKVMDClient
from .scanner import HoverDiscoveryScanner


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="hover-scanner")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("control-server")
    smoke = subparsers.add_parser("smoke-test")
    smoke.add_argument("--verbose", action="store_true")
    scan = subparsers.add_parser("scan-once")
    scan.add_argument("--verbose", action="store_true")
    return parser.parse_args()


def _build_client(settings: HoverScannerSettings) -> HoverScannerKVMDClient:
    return HoverScannerKVMDClient(
        base_url=settings.kvmd_base_url,
        username=settings.kvmd_username,
        password=settings.kvmd_password,
        token=settings.kvmd_token,
        verify_tls=settings.kvmd_verify_tls,
        timeout=settings.kvmd_timeout,
    )


def main() -> int:
    args = parse_args()
    logging.basicConfig(
        level=logging.DEBUG if getattr(args, "verbose", False) else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if args.command == "control-server":
        return control_server_main()

    settings = HoverScannerSettings.from_env()
    client = _build_client(settings)
    if args.command == "smoke-test":
        print(
            json.dumps(
                {
                    "info": client.get_info(),
                    "hid": client.get_hid_state(),
                    "streamer": client.get_streamer_state(),
                },
                indent=2,
            )
        )
        return 0
    if args.command == "scan-once":
        scanner = HoverDiscoveryScanner(client, settings)
        summary = scanner.run_scan()
        print(
            json.dumps(
                {
                    "points_scanned": summary.points_scanned,
                    "stopped": summary.stopped,
                    "discoveries": [
                        {
                            "x": item.point.x,
                            "y": item.point.y,
                            "changed_pixels": item.changed_pixels,
                            "snapshot_path": str(item.snapshot_path),
                            "diff_path": str(item.diff_path),
                        }
                        for item in summary.discoveries
                    ],
                },
                indent=2,
            )
        )
        return 0
    return 1
