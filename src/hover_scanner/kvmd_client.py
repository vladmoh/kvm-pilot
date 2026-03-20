from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import requests
import urllib3
from urllib3.exceptions import InsecureRequestWarning

from .exceptions import HoverScannerClientError

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class HoverScannerKVMDClient:
    base_url: str
    username: str | None = None
    password: str | None = None
    token: str | None = None
    verify_tls: bool = False
    timeout: float = 10.0
    session: requests.Session = field(default_factory=requests.Session)

    _INFO = "/api/info"
    _HID = "/api/hid"
    _STREAMER = "/api/streamer"
    _SNAPSHOT = "/api/streamer/snapshot"
    _SEND_MOUSE_MOVE = "/api/hid/events/send_mouse_move"

    def __post_init__(self) -> None:
        if self.username and self.password:
            self.session.auth = (self.username, self.password)
        if self.token:
            self.session.headers["Authorization"] = f"Bearer {self.token}"
        if not self.verify_tls:
            urllib3.disable_warnings(InsecureRequestWarning)

    def _request(self, method: str, route: str, expect_json: bool = True, **kwargs: Any) -> Any:
        response = self.session.request(
            method=method,
            url=f"{self.base_url.rstrip('/')}{route}",
            verify=self.verify_tls,
            timeout=self.timeout,
            **kwargs,
        )
        LOGGER.debug("kvmd_request route=%s status=%s params=%s", route, response.status_code, kwargs.get("params"))
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            raise HoverScannerClientError(f"KVMD request failed: {method} {route} status={response.status_code}") from exc
        if not expect_json:
            return response.content, response.headers.get("Content-Type", "application/octet-stream")
        return response.json() if response.content else {}

    def get_info(self) -> dict[str, Any]:
        return self._request("GET", self._INFO)

    def get_hid_state(self) -> dict[str, Any]:
        return self._request("GET", self._HID)

    def get_streamer_state(self) -> dict[str, Any]:
        return self._request("GET", self._STREAMER)

    def capture_snapshot(self) -> tuple[bytes, str]:
        return self._request("GET", self._SNAPSHOT, expect_json=False)

    def send_mouse_move(self, to_x: int, to_y: int) -> dict[str, Any]:
        return self._request("POST", self._SEND_MOUSE_MOVE, params={"to_x": str(to_x), "to_y": str(to_y)})
