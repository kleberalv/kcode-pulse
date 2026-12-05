import time

import pytest

pytest.importorskip("websocket")

from fake_ghub import FakeGHub  # noqa: E402
from kcode_pulse.ghub import DeviceRegistry, GHubClient  # noqa: E402


def _wait(cond, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


def test_client_reads_all_devices_including_headset():
    server = FakeGHub()
    registry = DeviceRegistry()
    client = GHubClient(registry, url=server.url, refresh_seconds=3600)
    client.start()
    try:
        assert _wait(
            lambda: all(d.percentage is not None for d in registry.snapshot()) and len(registry.snapshot()) == 3
        )
        snap = {d.device_id: d for d in registry.snapshot()}
        assert snap["dev3"].percentage == 60 and snap["dev3"].charging is True
        assert "Origin: file://" in server.headers
        assert "Sec-WebSocket-Protocol: json" in server.headers
        paths = [(m["verb"], m["path"]) for m in server.received]
        assert ("SUBSCRIBE", "/battery/state/changed") in paths

        server.push_battery("dev2", 48)
        assert _wait(lambda: {d.device_id: d.percentage for d in registry.snapshot()}["dev2"] == 48)
    finally:
        client.stop()
        server.close()
