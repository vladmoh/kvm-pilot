import requests

from kvm_pilot.kvmd_client import KVMDClient


class DummyResponse:
    def __init__(self, payload=None, content=b"{}", text="{}") -> None:
        self._payload = payload or {}
        self.content = content
        self.text = text

    def raise_for_status(self) -> None:
        return None

    def json(self):
        return self._payload


class RecordingSession:
    def __init__(self) -> None:
        self.auth = None
        self.calls: list[dict[str, object]] = []

    def request(self, **kwargs):
        self.calls.append(kwargs)
        return DummyResponse()


def build_client() -> tuple[KVMDClient, RecordingSession]:
    session = RecordingSession()
    client = KVMDClient(
        base_url="https://127.0.0.1",
        username="admin",
        password="secret",
        verify_ssl=False,
        timeout=3.5,
        session=session,  # type: ignore[arg-type]
    )
    return client, session


def test_print_text_uses_raw_body():
    client, session = build_client()

    client.print_text("SMOKE TEST")

    assert session.calls == [
        {
            "method": "POST",
            "url": "https://127.0.0.1/api/hid/print",
            "timeout": 3.5,
            "verify": False,
            "data": b"SMOKE TEST",
        }
    ]


def test_send_shortcut_uses_query_params():
    client, session = build_client()

    client.send_shortcut(["ControlLeft", "KeyL"])

    assert session.calls == [
        {
            "method": "POST",
            "url": "https://127.0.0.1/api/hid/events/send_shortcut",
            "timeout": 3.5,
            "verify": False,
            "params": {"keys": "ControlLeft,KeyL"},
        }
    ]


def test_press_key_uses_query_params_with_optional_flags():
    client, session = build_client()

    client.press_key("Enter", state=True, finish=False)

    assert session.calls == [
        {
            "method": "POST",
            "url": "https://127.0.0.1/api/hid/events/send_key",
            "timeout": 3.5,
            "verify": False,
            "params": {"key": "Enter", "state": "true", "finish": "false"},
        }
    ]


def test_move_mouse_relative_uses_relative_endpoint():
    client, session = build_client()

    client.move_mouse(2, -3)

    assert session.calls == [
        {
            "method": "POST",
            "url": "https://127.0.0.1/api/hid/events/send_mouse_relative",
            "timeout": 3.5,
            "verify": False,
            "params": {"delta_x": "2", "delta_y": "-3"},
        }
    ]


def test_move_mouse_to_uses_absolute_endpoint():
    client, session = build_client()

    client.move_mouse_to(0, 0)

    assert session.calls == [
        {
            "method": "POST",
            "url": "https://127.0.0.1/api/hid/events/send_mouse_move",
            "timeout": 3.5,
            "verify": False,
            "params": {"to_x": "0", "to_y": "0"},
        }
    ]


def test_press_mouse_button_uses_query_params():
    client, session = build_client()

    client.press_mouse_button("left", state=True)

    assert session.calls == [
        {
            "method": "POST",
            "url": "https://127.0.0.1/api/hid/events/send_mouse_button",
            "timeout": 3.5,
            "verify": False,
            "params": {"button": "left", "state": "true"},
        }
    ]


def test_client_sets_basic_auth_on_session():
    client, session = build_client()

    assert client.session is session  # type: ignore[comparison-overlap]
    assert session.auth == ("admin", "secret")
