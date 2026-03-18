from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

import requests
import urllib3
from urllib3.exceptions import InsecureRequestWarning

from .exceptions import KVMDClientError

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class ScreenScribeKVMDClient:
    base_url: str
    username: str | None = None
    password: str | None = None
    verify_tls: bool = False
    timeout: float = 10.0
    session: requests.Session = field(default_factory=requests.Session)

    _INFO = "/api/info"
    _HID = "/api/hid"
    _HID_KEYMAPS = "/api/hid/keymaps"
    _STREAMER = "/api/streamer"
    _STREAMER_SNAPSHOT = "/api/streamer/snapshot"
    _HID_PRINT = "/api/hid/print"
    _SEND_SHORTCUT = "/api/hid/events/send_shortcut"
    _SEND_KEY = "/api/hid/events/send_key"
    _SEND_MOUSE_MOVE = "/api/hid/events/send_mouse_move"
    _SEND_MOUSE_RELATIVE = "/api/hid/events/send_mouse_relative"
    _SEND_MOUSE_BUTTON = "/api/hid/events/send_mouse_button"
    _SEND_MOUSE_WHEEL = "/api/hid/events/send_mouse_wheel"
    _RESET_HID = "/api/hid/reset"

    def __post_init__(self) -> None:
        if self.username and self.password:
            self.session.auth = (self.username, self.password)
        if not self.verify_tls:
            urllib3.disable_warnings(InsecureRequestWarning)

    def _url(self, route: str) -> str:
        return f"{self.base_url.rstrip('/')}{route}"

    def _request(self, method: str, route: str, expect_json: bool = True, **kwargs: Any) -> Any:
        started = time.perf_counter()
        response = self.session.request(
            method=method,
            url=self._url(route),
            verify=self.verify_tls,
            timeout=self.timeout,
            **kwargs,
        )
        duration_ms = int((time.perf_counter() - started) * 1000)
        LOGGER.debug(
            "kvmd_request route=%s status=%s duration_ms=%s params=%s",
            route,
            response.status_code,
            duration_ms,
            kwargs.get("params"),
        )
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            raise KVMDClientError(
                f"KVMD request failed: {method} {route} status={response.status_code}"
            ) from exc
        if not expect_json:
            return response.content, response.headers.get("Content-Type", "application/octet-stream")
        if not response.content:
            return {}
        try:
            return response.json()
        except ValueError as exc:
            raise KVMDClientError(f"Expected JSON response from {route}") from exc

    def get_info(self) -> dict[str, Any]:
        return self._request("GET", self._INFO)

    def get_hid_state(self) -> dict[str, Any]:
        return self._request("GET", self._HID)

    def get_keymaps(self) -> dict[str, Any]:
        return self._request("GET", self._HID_KEYMAPS)

    def get_streamer_state(self) -> dict[str, Any]:
        return self._request("GET", self._STREAMER)

    def capture_snapshot(self) -> tuple[bytes, str]:
        return self._request("GET", self._STREAMER_SNAPSHOT, expect_json=False)

    def print_text(
        self,
        text: str,
        keymap: str | None = None,
        limit: int | None = None,
        slow: bool = False,
        delay: int | None = None,
    ) -> dict[str, Any]:
        params: dict[str, str | int] = {}
        if keymap:
            params["keymap"] = keymap
        if limit is not None:
            params["limit"] = limit
        if slow:
            params["slow"] = "true"
        if delay is not None:
            params["delay"] = delay
        return self._request("POST", self._HID_PRINT, data=text.encode("utf-8"), params=params or None)

    def send_shortcut(self, keys: list[str]) -> dict[str, Any]:
        return self._request("POST", self._SEND_SHORTCUT, params={"keys": ",".join(keys)})

    def send_key(self, key: str, state: bool | None = None, finish: bool = False) -> dict[str, Any]:
        params: dict[str, str] = {"key": key}
        if state is not None:
            params["state"] = str(state).lower()
        if finish:
            params["finish"] = "true"
        return self._request("POST", self._SEND_KEY, params=params)

    def send_mouse_move(self, to_x: int, to_y: int) -> dict[str, Any]:
        return self._request(
            "POST",
            self._SEND_MOUSE_MOVE,
            params={"to_x": str(to_x), "to_y": str(to_y)},
        )

    def send_mouse_relative(self, delta_x: int, delta_y: int) -> dict[str, Any]:
        return self._request(
            "POST",
            self._SEND_MOUSE_RELATIVE,
            params={"delta_x": str(delta_x), "delta_y": str(delta_y)},
        )

    def send_mouse_button(self, button: str, state: bool | None = None) -> dict[str, Any]:
        params: dict[str, str] = {"button": button}
        if state is not None:
            params["state"] = str(state).lower()
        return self._request("POST", self._SEND_MOUSE_BUTTON, params=params)

    def send_mouse_wheel(self, delta_x: int = 0, delta_y: int = 0) -> dict[str, Any]:
        return self._request(
            "POST",
            self._SEND_MOUSE_WHEEL,
            params={"delta_x": str(delta_x), "delta_y": str(delta_y)},
        )

    def reset_hid(self) -> dict[str, Any]:
        return self._request("POST", self._RESET_HID)
