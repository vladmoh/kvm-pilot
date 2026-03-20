from __future__ import annotations

from pathlib import Path

from hover_scanner.control_server import HoverScannerControllerState


def test_controller_state_process_payload(tmp_path: Path):
    state = HoverScannerControllerState(
        settings_path=tmp_path / "settings.json",
        pid_path=tmp_path / "hover-scanner.pid",
    )

    payload = state.process_payload()

    assert payload["running"] is True
    assert payload["scanner_running"] is False
    assert payload["pid"] > 0


def test_controller_state_saves_settings(tmp_path: Path):
    state = HoverScannerControllerState(
        settings_path=tmp_path / "settings.json",
        pid_path=tmp_path / "hover-scanner.pid",
    )

    payload = state.save_settings({"step_size": 75, "discoveries_dir": "discoveries/test"})

    assert payload["step_size"] == 75
    assert payload["discoveries_dir"] == "discoveries/test"
