from __future__ import annotations

import json
import logging
import os
import signal
import threading
import time
import urllib.request
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .config import DEFAULT_KVMD_BASE_URL, DEFAULT_KVMD_VERIFY_TLS, DEFAULT_OPENAI_MODEL, ScreenScribeSettings
from .editor_controller import EditorController
from .kvmd_client import ScreenScribeKVMDClient
from .typing_engine import TypingEngine

LOGGER = logging.getLogger(__name__)
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
DEFAULT_SETTINGS_PATH = Path("/etc/kvmd/user/screen-scribe-settings.json")
DEFAULT_PID_PATH = Path("/run/screen-scribe-controller.pid")
HOVER_SETTINGS_PATH = Path("/etc/kvmd/user/hover-scanner-settings.json")
HOVER_API_ROOT = "http://127.0.0.1:8766/api/hover-scanner"
DEFAULT_COVERAGE_RATIO = 0.1
DEFAULT_HOVER_MAX_POINTS = 10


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


def _load_json_file(path: Path) -> dict[str, object]:
    if not path.exists():
        return {}
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return {}
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError("Settings file must contain a JSON object")
    return payload


def _request_json(url: str, method: str = "GET", payload: dict[str, object] | None = None) -> dict[str, Any]:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def _build_runtime_settings(path: Path) -> tuple[ScreenScribeSettings, str]:
    raw = _load_json_file(path)
    settings = ScreenScribeSettings.from_env()
    settings.openai_api_key = str(raw.get("openaiApiKey") or settings.openai_api_key or "") or None
    settings.openai_model = str(raw.get("openaiModel") or settings.openai_model or DEFAULT_OPENAI_MODEL)
    settings.screen_scribe_words_per_minute = max(1, int(raw.get("wordsPerMinute") or settings.screen_scribe_words_per_minute))
    settings.screen_scribe_typing_delay_ms = max(0, int(raw.get("typingDelayMs") or settings.screen_scribe_typing_delay_ms))
    settings.screen_scribe_post_action_delay_ms = max(0, int(raw.get("postActionDelayMs") or settings.screen_scribe_post_action_delay_ms))
    settings.screen_scribe_max_chars_per_run = max(1, int(raw.get("maxChars") or settings.screen_scribe_max_chars_per_run))
    settings.kvmd_base_url = os.getenv("KVMD_BASE_URL", settings.kvmd_base_url or DEFAULT_KVMD_BASE_URL)
    settings.kvmd_verify_tls = os.getenv("KVMD_VERIFY_TLS", str(DEFAULT_KVMD_VERIFY_TLS)).strip().lower() in {"1", "true", "yes", "on"}
    template_text = str(raw.get("templateOverride") or "")
    return settings, template_text


@dataclass(slots=True)
class ScreenScribeControllerState:
    settings_path: Path = DEFAULT_SETTINGS_PATH
    pid_path: Path = DEFAULT_PID_PATH
    worker: threading.Thread | None = None
    stop_event: threading.Event = field(default_factory=threading.Event)
    lock: threading.Lock = field(default_factory=threading.Lock)
    started_at: float | None = None
    last_result: dict[str, Any] | None = None
    current_status: dict[str, Any] = field(default_factory=lambda: {"phase": "idle"})

    def is_running(self) -> bool:
        return self.worker is not None and self.worker.is_alive()

    def process_payload(self) -> dict[str, Any]:
        pid = os.getpid()
        return {
            "running": _pid_exists(pid),
            "pid": pid,
            "worker_running": self.is_running(),
            "pid_file": str(self.pid_path),
        }

    def status_payload(self) -> dict[str, Any]:
        return {
            "process": self.process_payload(),
            "running": self.is_running(),
            "started_at": self.started_at,
            "current_status": self.current_status,
            "last_result": self.last_result,
        }

    def start(self) -> dict[str, Any]:
        with self.lock:
            if self.is_running():
                return self.status_payload()
            self.stop_event = threading.Event()
            self.started_at = time.time()
            self.current_status = {"phase": "starting"}
            self.last_result = None
            self.worker = threading.Thread(target=self._run, daemon=True, name="screen-scribe-controller")
            self.worker.start()
            return self.status_payload()

    def stop(self) -> dict[str, Any]:
        self.stop_event.set()
        self.current_status = {"phase": "stopping" if self.is_running() else "idle"}
        try:
            _request_json(f"{HOVER_API_ROOT}/stop", "POST", {})
        except Exception:
            pass
        return self.status_payload()

    def _run(self) -> None:
        try:
            settings, template_text = _build_runtime_settings(self.settings_path)
            if not template_text.strip():
                raise RuntimeError("Template Override is required.")
            text = template_text[: settings.screen_scribe_max_chars_per_run]
            client = ScreenScribeKVMDClient(
                base_url=settings.kvmd_base_url,
                username=settings.kvmd_username,
                password=settings.kvmd_password,
                verify_tls=settings.kvmd_verify_tls,
                timeout=10.0,
            )
            typing_engine = TypingEngine(kvmd_client=client, settings=settings)
            editor = EditorController(typing_engine=typing_engine)
            cycle = 0
            while not self.stop_event.is_set():
                cycle += 1
                self.current_status = {"phase": "typing", "cycle": cycle}
                if not editor.type_template(text, stop_requested=self.stop_event.is_set):
                    break
                if self._sleep_or_stop(settings.screen_scribe_post_action_delay_ms / 1000.0):
                    break
                self.current_status = {"phase": "saving", "cycle": cycle}
                if not editor.save_file(stop_requested=self.stop_event.is_set):
                    break
                if self._sleep_or_stop(settings.screen_scribe_post_action_delay_ms / 1000.0):
                    break
                self.current_status = {"phase": "hover_scan", "cycle": cycle}
                self._run_hover_scan()
                if self.stop_event.is_set():
                    break
                self.current_status = {"phase": "clearing", "cycle": cycle}
                if not typing_engine.send_shortcut(["ControlLeft", "KeyA"], stop_requested=self.stop_event.is_set):
                    break
                if not typing_engine.send_key_sequence(["Delete"], stop_requested=self.stop_event.is_set):
                    break
                if not editor.save_file(stop_requested=self.stop_event.is_set):
                    break
                if self._sleep_or_stop(settings.screen_scribe_post_action_delay_ms / 1000.0):
                    break
            self.last_result = {"stopped": True, "cycles_completed": cycle}
            self.current_status = {"phase": "idle"}
        except Exception as exc:  # pragma: no cover
            LOGGER.exception("screen scribe control server failed")
            self.last_result = {"error": str(exc)}
            self.current_status = {"phase": "error", "error": str(exc)}
        finally:
            self.started_at = None

    def _run_hover_scan(self) -> None:
        hover_settings = _load_json_file(HOVER_SETTINGS_PATH)
        max_points = int(hover_settings.get("max_points") or DEFAULT_HOVER_MAX_POINTS)
        _request_json(
            f"{HOVER_API_ROOT}/start",
            "POST",
            {"coverage_ratio": DEFAULT_COVERAGE_RATIO, "max_points": max(1, max_points)},
        )
        while not self.stop_event.is_set():
            status = _request_json(f"{HOVER_API_ROOT}/status")
            result = status.get("result", {})
            scanning = bool(result.get("scanning"))
            phase = str(result.get("current_status", {}).get("phase", "unknown"))
            self.current_status = {"phase": "hover_scan", "hover_phase": phase}
            if not scanning and phase in {"idle", "error"}:
                if phase == "error":
                    error = result.get("last_result", {}).get("error") or result.get("current_status", {}).get("error")
                    if error:
                        raise RuntimeError(f"Hover scan failed: {error}")
                return
            if self._sleep_or_stop(0.25):
                return

    def _sleep_or_stop(self, seconds: float) -> bool:
        deadline = time.time() + max(0.0, seconds)
        while time.time() < deadline:
            if self.stop_event.is_set():
                return True
            time.sleep(0.1)
        return self.stop_event.is_set()


class ScreenScribeRequestHandler(BaseHTTPRequestHandler):
    server: "ScreenScribeHTTPServer"

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/screen-scribe/process":
            self._send_json({"ok": True, "result": self.server.state.process_payload()})
            return
        if self.path == "/api/screen-scribe/status":
            self._send_json({"ok": True, "result": self.server.state.status_payload()})
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        if self.path == "/api/screen-scribe/start":
            self._send_json({"ok": True, "result": self.server.state.start()})
            return
        if self.path == "/api/screen-scribe/stop":
            self._send_json({"ok": True, "result": self.server.state.stop()})
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        LOGGER.info("screen_scribe_api %s", format % args)

    def _send_json(self, payload: dict[str, Any], *, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class ScreenScribeHTTPServer(ThreadingHTTPServer):
    def __init__(self, server_address: tuple[str, int], state: ScreenScribeControllerState):
        super().__init__(server_address, ScreenScribeRequestHandler)
        self.state = state


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    state = ScreenScribeControllerState()
    state.pid_path.parent.mkdir(parents=True, exist_ok=True)
    _terminate_existing_instance(state.pid_path)
    state.pid_path.write_text(str(os.getpid()), encoding="utf-8")
    server = ScreenScribeHTTPServer((DEFAULT_HOST, DEFAULT_PORT), state)
    LOGGER.info("screen_scribe_control_server listening on %s:%s", DEFAULT_HOST, DEFAULT_PORT)
    try:
        server.serve_forever()
    finally:
        if state.pid_path.exists():
            state.pid_path.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
