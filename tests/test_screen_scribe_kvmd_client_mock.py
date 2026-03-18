from screen_scribe.kvmd_client import ScreenScribeKVMDClient


class DummyResponse:
    def __init__(self, payload=None, content=b"{}", content_type="application/json", status_code=200):
        self._payload = payload or {}
        self.content = content
        self.headers = {"Content-Type": content_type}
        self.status_code = status_code

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


class RecordingSession:
    def __init__(self):
        self.auth = None
        self.calls = []

    def request(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs["url"].endswith("/api/streamer/snapshot"):
            return DummyResponse(content=b"img", content_type="image/jpeg")
        return DummyResponse()


def test_kvmd_client_formats_requests():
    session = RecordingSession()
    client = ScreenScribeKVMDClient(
        base_url="https://127.0.0.1",
        username="admin",
        password="secret",
        session=session,
    )

    client.get_info()
    client.print_text("hello", keymap="us", limit=10)
    client.send_shortcut(["ControlLeft", "KeyS"])
    snapshot = client.capture_snapshot()

    assert session.auth == ("admin", "secret")
    assert session.calls[0]["url"] == "https://127.0.0.1/api/info"
    assert session.calls[1]["params"] == {"keymap": "us", "limit": 10}
    assert session.calls[2]["params"] == {"keys": "ControlLeft,KeyS"}
    assert snapshot == (b"img", "image/jpeg")
