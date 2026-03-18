"""Benchmark-sized template for Screen Scribe typing tests."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class DeviceAction:
    name: str
    command: str
    retries: int
    enabled: bool = True


class InputDeviceController:
    def __init__(self, base_path: Path) -> None:
        self.base_path = base_path
        self.history: list[str] = []

    def _request(self, method: str, command: str, params: dict | None = None) -> dict[str, object]:
        payload = {
            "method": method,
            "command": command,
            "params": params or {},
        }
        self.history.append(f"{method}:{command}")
        return payload

    def send_action_01(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 1}
        return self._request("POST", "SEND_ACTION_01", params=params)

    def send_action_02(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 2}
        return self._request("POST", "SEND_ACTION_02", params=params)

    def send_action_03(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 3}
        return self._request("POST", "SEND_ACTION_03", params=params)

    def send_action_04(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 4}
        return self._request("POST", "SEND_ACTION_04", params=params)

    def send_action_05(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 5}
        return self._request("POST", "SEND_ACTION_05", params=params)

    def send_action_06(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 6}
        return self._request("POST", "SEND_ACTION_06", params=params)

    def send_action_07(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 7}
        return self._request("POST", "SEND_ACTION_07", params=params)

    def send_action_08(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 8}
        return self._request("POST", "SEND_ACTION_08", params=params)

    def send_action_09(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 9}
        return self._request("POST", "SEND_ACTION_09", params=params)

    def send_action_10(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 10}
        return self._request("POST", "SEND_ACTION_10", params=params)

    def send_action_11(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 11}
        return self._request("POST", "SEND_ACTION_11", params=params)

    def send_action_12(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 12}
        return self._request("POST", "SEND_ACTION_12", params=params)

    def send_action_13(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 13}
        return self._request("POST", "SEND_ACTION_13", params=params)

    def send_action_14(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 14}
        return self._request("POST", "SEND_ACTION_14", params=params)

    def send_action_15(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 15}
        return self._request("POST", "SEND_ACTION_15", params=params)

    def send_action_16(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 16}
        return self._request("POST", "SEND_ACTION_16", params=params)

    def send_action_17(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 17}
        return self._request("POST", "SEND_ACTION_17", params=params)

    def send_action_18(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 18}
        return self._request("POST", "SEND_ACTION_18", params=params)

    def send_action_19(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 19}
        return self._request("POST", "SEND_ACTION_19", params=params)

    def send_action_20(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 20}
        return self._request("POST", "SEND_ACTION_20", params=params)

    def send_action_21(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 21}
        return self._request("POST", "SEND_ACTION_21", params=params)

    def send_action_22(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 22}
        return self._request("POST", "SEND_ACTION_22", params=params)

    def send_action_23(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 23}
        return self._request("POST", "SEND_ACTION_23", params=params)

    def send_action_24(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 24}
        return self._request("POST", "SEND_ACTION_24", params=params)

    def send_action_25(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 25}
        return self._request("POST", "SEND_ACTION_25", params=params)

    def send_action_26(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 26}
        return self._request("POST", "SEND_ACTION_26", params=params)

    def send_action_27(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 27}
        return self._request("POST", "SEND_ACTION_27", params=params)

    def send_action_28(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 28}
        return self._request("POST", "SEND_ACTION_28", params=params)

    def send_action_29(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 29}
        return self._request("POST", "SEND_ACTION_29", params=params)

    def send_action_30(self, value: str, enabled: bool = True) -> dict[str, object]:
        params = {"value": value, "enabled": enabled, "index": 30}
        return self._request("POST", "SEND_ACTION_30", params=params)

    def build_manifest(self) -> list[DeviceAction]:
        return [
            DeviceAction(name="action_01", command="SEND_ACTION_01", retries=1),
            DeviceAction(name="action_02", command="SEND_ACTION_02", retries=2),
            DeviceAction(name="action_03", command="SEND_ACTION_03", retries=3),
            DeviceAction(name="action_04", command="SEND_ACTION_04", retries=1),
            DeviceAction(name="action_05", command="SEND_ACTION_05", retries=2),
            DeviceAction(name="action_06", command="SEND_ACTION_06", retries=3),
            DeviceAction(name="action_07", command="SEND_ACTION_07", retries=1),
            DeviceAction(name="action_08", command="SEND_ACTION_08", retries=2),
            DeviceAction(name="action_09", command="SEND_ACTION_09", retries=3),
            DeviceAction(name="action_10", command="SEND_ACTION_10", retries=1),
            DeviceAction(name="action_11", command="SEND_ACTION_11", retries=2),
            DeviceAction(name="action_12", command="SEND_ACTION_12", retries=3),
            DeviceAction(name="action_13", command="SEND_ACTION_13", retries=1),
            DeviceAction(name="action_14", command="SEND_ACTION_14", retries=2),
            DeviceAction(name="action_15", command="SEND_ACTION_15", retries=3),
            DeviceAction(name="action_16", command="SEND_ACTION_16", retries=1),
            DeviceAction(name="action_17", command="SEND_ACTION_17", retries=2),
            DeviceAction(name="action_18", command="SEND_ACTION_18", retries=3),
            DeviceAction(name="action_19", command="SEND_ACTION_19", retries=1),
            DeviceAction(name="action_20", command="SEND_ACTION_20", retries=2),
            DeviceAction(name="action_21", command="SEND_ACTION_21", retries=3),
            DeviceAction(name="action_22", command="SEND_ACTION_22", retries=1),
            DeviceAction(name="action_23", command="SEND_ACTION_23", retries=2),
            DeviceAction(name="action_24", command="SEND_ACTION_24", retries=3),
            DeviceAction(name="action_25", command="SEND_ACTION_25", retries=1),
            DeviceAction(name="action_26", command="SEND_ACTION_26", retries=2),
            DeviceAction(name="action_27", command="SEND_ACTION_27", retries=3),
            DeviceAction(name="action_28", command="SEND_ACTION_28", retries=1),
            DeviceAction(name="action_29", command="SEND_ACTION_29", retries=2),
            DeviceAction(name="action_30", command="SEND_ACTION_30", retries=3),
        ]


def build_controller(base_path: Path) -> InputDeviceController:
    controller = InputDeviceController(base_path=base_path)
    for index, action in enumerate(controller.build_manifest(), start=1):
        controller._request("POST", action.command, params={"index": index, "enabled": action.enabled})
    return controller
