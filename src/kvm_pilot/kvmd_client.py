from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import requests
import urllib3
from urllib3.exceptions import InsecureRequestWarning

from .exceptions import HidUnavailableError, KVMDRequestError
from .models import HidState


@dataclass(slots=True)
class KVMDClient:
    base_url: str
    username: str | None = None
    password: str | None = None
    verify_ssl: bool = True
    timeout: float = 10.0
    session: requests.Session = field(default_factory=requests.Session)

    _HID_STATE_PATH = "/api/hid"
    _PRINT_PATH = "/api/hid/print"
    _KEY_PATH = "/api/hid/events/send_key"
    _SHORTCUT_PATH = "/api/hid/events/send_shortcut"
    _MOUSE_MOVE_PATH = "/api/hid/events/send_mouse_move"
    _MOUSE_RELATIVE_PATH = "/api/hid/events/send_mouse_relative"
    _MOUSE_BUTTON_PATH = "/api/hid/events/send_mouse_button"

    def __post_init__(self) -> None:
        if self.username and self.password:
            self.session.auth = (self.username, self.password)
        if not self.verify_ssl:
            urllib3.disable_warnings(InsecureRequestWarning)

    def _url(self, path: str) -> str:
        return f"{self.base_url.rstrip('/')}{path}"

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        response = self.session.request(
            method=method,
            url=self._url(path),
            timeout=self.timeout,
            verify=self.verify_ssl,
            **kwargs,
        )
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            raise KVMDRequestError(f"KVMD request failed: {method} {path}") from exc
        if not response.content:
            return {}
        try:
            return response.json()
        except ValueError:
            return {"raw": response.text}

    def get_hid_state(self) -> HidState:
        payload = self._request("GET", self._HID_STATE_PATH)
        result = payload.get("result", payload)
        keyboard_ready = self._extract_ready_flag(result, "keyboard")
        mouse_ready = self._extract_ready_flag(result, "mouse")
        return HidState(keyboard_ready=keyboard_ready, mouse_ready=mouse_ready)

    def _extract_ready_flag(self, result: dict[str, Any], device: str) -> bool:
        device_state = result.get(device, {})
        for key in ("online", "enabled", "connected", "ready"):
            value = device_state.get(key)
            if isinstance(value, bool):
                return value
        return bool(device_state) or bool(result.get(f"{device}_ready", False))

    def ensure_mouse_ready(self) -> None:
        state = self.get_hid_state()
        if not state.mouse_ready:
            raise HidUnavailableError("Mouse HID is not ready")

    def print_text(self, text: str) -> None:
        self._request("POST", self._PRINT_PATH, data=text.encode("utf-8"))

    def press_key(self, key: str, state: bool | None = None, finish: bool | None = None) -> None:
        params: dict[str, str] = {"key": key}
        if state is not None:
            params["state"] = str(state).lower()
        if finish is not None:
            params["finish"] = str(finish).lower()
        self._request("POST", self._KEY_PATH, params=params)

    def send_shortcut(self, keys: list[str]) -> None:
        self._request("POST", self._SHORTCUT_PATH, params={"keys": ",".join(keys)})

    def move_mouse_to(self, to_x: int, to_y: int) -> None:
        self._request(
            "POST",
            self._MOUSE_MOVE_PATH,
            params={"to_x": str(to_x), "to_y": str(to_y)},
        )

    def move_mouse(self, delta_x: int, delta_y: int) -> None:
        self._request(
            "POST",
            self._MOUSE_RELATIVE_PATH,
            params={"delta_x": str(delta_x), "delta_y": str(delta_y)},
        )

    def press_mouse_button(self, button: str, state: bool | None = None) -> None:
        params: dict[str, str] = {"button": button}
        if state is not None:
            params["state"] = str(state).lower()
        self._request("POST", self._MOUSE_BUTTON_PATH, params=params)
