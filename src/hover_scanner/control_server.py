from __future__ import annotations

import json
import logging
import os
import signal
import threading
import time
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .config import (
    DEFAULT_HOST,
    DEFAULT_PID_PATH,
    DEFAULT_PORT,
    DEFAULT_SETTINGS_PATH,
    HoverScannerSettings,
    load_settings_file,
    save_settings_file,
)
from .kvmd_client import HoverScannerKVMDClient
from .scanner import HoverDiscoveryScanner

LOGGER = logging.getLogger(__name__)


def _pid_exists(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _read_pid(path: Path) -> int | None:
    if not path.exists():
        return None
    try:
        return int(path.read_text(encoding="utf-8").strip())
    except (TypeError, ValueError):
        return None


def _terminate_existing_instance(pid_path: Path) -> None:
    pid = _read_pid(pid_path)
    if pid is None or pid == os.getpid() or not _pid_exists(pid):
        return
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return
    deadline = time.time() + 5.0
    while time.time() < deadline:
        if not _pid_exists(pid):
            break
        time.sleep(0.1)


@dataclass(slots=True)
class HoverScannerControllerState:
    settings_path: Path = DEFAULT_SETTINGS_PATH
    pid_path: Path = DEFAULT_PID_PATH
    worker: threading.Thread | None = None
    stop_event: threading.Event = field(default_factory=threading.Event)
    lock: threading.Lock = field(default_factory=threading.Lock)
    started_at: float | None = None
    last_result: dict[str, Any] | None = None
    current_status: dict[str, Any] = field(default_factory=lambda: {"phase": "idle"})

    def is_scanning(self) -> bool:
        return self.worker is not None and self.worker.is_alive()

    def save_settings(self, payload: dict[str, object]) -> dict[str, object]:
        current = load_settings_file(self.settings_path)
        current.update(payload)
        settings = HoverScannerSettings.from_dict(current)
        save_settings_file(self.settings_path, settings.to_public_dict())
        return settings.to_public_dict()

    def process_payload(self) -> dict[str, Any]:
        pid = os.getpid()
        return {
            "running": _pid_exists(pid),
            "pid": pid,
            "scanner_running": self.is_scanning(),
            "pid_file": str(self.pid_path),
        }

    def status_payload(self) -> dict[str, Any]:
        return {
            "process": self.process_payload(),
            "scanning": self.is_scanning(),
            "started_at": self.started_at,
            "current_status": self.current_status,
            "last_result": self.last_result,
        }

    def start_scan(self, overrides: dict[str, object] | None = None) -> dict[str, Any]:
        with self.lock:
            if self.is_scanning():
                return self.status_payload()
            settings_payload = load_settings_file(self.settings_path)
            if overrides:
                settings_payload.update(overrides)
            settings = HoverScannerSettings.from_dict(settings_payload)
            self.stop_event = threading.Event()
            self.started_at = time.time()
            self.current_status = {"phase": "starting"}
            self.last_result = None
            self.worker = threading.Thread(target=self._run_scan, args=(settings,), daemon=True, name="hover-scanner")
            self.worker.start()
            return self.status_payload()

    def stop_scan(self) -> dict[str, Any]:
        self.stop_event.set()
        self.current_status = {"phase": "stopping" if self.is_scanning() else "idle"}
        return self.status_payload()

    def _run_scan(self, settings: HoverScannerSettings) -> None:
        client = HoverScannerKVMDClient(
            base_url=settings.kvmd_base_url,
            username=settings.kvmd_username,
            password=settings.kvmd_password,
            token=settings.kvmd_token,
            verify_tls=settings.kvmd_verify_tls,
            timeout=settings.kvmd_timeout,
        )
        scanner = HoverDiscoveryScanner(client, settings)

        def progress_callback(payload: dict[str, object]) -> None:
            self.current_status = {"phase": "scanning", **payload}

        try:
            summary = scanner.run_scan(stop_requested=self.stop_event.is_set, progress_callback=progress_callback)
            self.last_result = {
                "stopped": summary.stopped,
                "points_scanned": summary.points_scanned,
                "geometry": {"width": summary.geometry.width, "height": summary.geometry.height},
                "discoveries": [
                    {
                        "x": record.point.x,
                        "y": record.point.y,
                        "changed_pixels": record.changed_pixels,
                        "change_ratio": record.change_ratio,
                        "snapshot_path": str(record.snapshot_path),
                        "diff_path": str(record.diff_path),
                        "discovered_at": record.discovered_at.isoformat(),
                    }
                    for record in summary.discoveries
                ],
            }
            self.current_status = {"phase": "idle"}
        except Exception as exc:  # pragma: no cover
            LOGGER.exception("hover scanner failed")
            self.last_result = {"error": str(exc)}
            self.current_status = {"phase": "error", "error": str(exc)}
        finally:
            self.started_at = None


class HoverScannerRequestHandler(BaseHTTPRequestHandler):
    server: "HoverScannerHTTPServer"

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/hover-scanner/process":
            self._send_json({"ok": True, "result": self.server.state.process_payload()})
            return
        if self.path == "/api/hover-scanner/health":
            self._send_json({"ok": True, "result": self.server.state.status_payload()})
            return
        if self.path == "/api/hover-scanner/status":
            self._send_json({"ok": True, "result": self.server.state.status_payload()})
            return
        if self.path == "/api/hover-scanner/settings":
            self._send_json({"ok": True, "result": load_settings_file(self.server.state.settings_path)})
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_PUT(self) -> None:  # noqa: N802
        if self.path != "/api/hover-scanner/settings":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        result = self.server.state.save_settings(self._read_json_body())
        self._send_json({"ok": True, "result": result})

    def do_POST(self) -> None:  # noqa: N802
        if self.path == "/api/hover-scanner/start":
            self._send_json({"ok": True, "result": self.server.state.start_scan(self._read_json_body(allow_empty=True))})
            return
        if self.path == "/api/hover-scanner/stop":
            self._send_json({"ok": True, "result": self.server.state.stop_scan()})
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        LOGGER.info("hover_scanner_api %s", format % args)

    def _read_json_body(self, *, allow_empty: bool = False) -> dict[str, object]:
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0 and allow_empty:
            return {}
        raw = self.rfile.read(length) if length else b"{}"
        if not raw.strip() and allow_empty:
            return {}
        payload = json.loads(raw.decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("JSON body must be an object")
        return payload

    def _send_json(self, payload: dict[str, Any], *, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class HoverScannerHTTPServer(ThreadingHTTPServer):
    def __init__(self, server_address: tuple[str, int], state: HoverScannerControllerState):
        super().__init__(server_address, HoverScannerRequestHandler)
        self.state = state


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    state = HoverScannerControllerState()
    state.pid_path.parent.mkdir(parents=True, exist_ok=True)
    _terminate_existing_instance(state.pid_path)
    state.pid_path.write_text(str(os.getpid()), encoding="utf-8")
    server = HoverScannerHTTPServer((DEFAULT_HOST, DEFAULT_PORT), state)
    LOGGER.info("hover_scanner_control_server listening on %s:%s", DEFAULT_HOST, DEFAULT_PORT)
    try:
        server.serve_forever()
    finally:
        if state.pid_path.exists():
            state.pid_path.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
