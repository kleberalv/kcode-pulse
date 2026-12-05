import time

from kcode_pulse.history import History
from kcode_pulse.hotkey import parse
from kcode_pulse.models import Device, DeviceKind
from kcode_pulse.sensors import Reading
from kcode_pulse.updates import UpdateChecker, is_newer, parse_version


def test_hotkey_parse():
    assert parse("Ctrl+Alt+K") == (0x0003, ord("K"))
    assert parse("Win+Alt+K") == (0x0009, ord("K"))
    assert parse("Ctrl+F5") == (0x0002, 0x74)
    assert parse("K") is None and parse("") is None and parse("Hyper+K") is None


def test_history_sensors_throttled_and_battery_deduplicated(tmp_path):
    h = History(tmp_path / "h.json")
    t = 1_000_000.0
    h.add_sensors([Reading("cpu.temp", "cpu", "T", 50, "°C")], now=t)
    h.add_sensors([Reading("cpu.temp", "cpu", "T", 51, "°C")], now=t + 3)  # antes de 10 s: ignora
    h.add_sensors([Reading("cpu.temp", "cpu", "T", 52, "°C")], now=t + 11)
    assert [p[1] for p in h.series("cpu.temp", 3600, now=t + 12)] == [50, 52]

    dev = Device("d1", "G522", DeviceKind.HEADSET, 60)
    h.add_devices([dev], now=t)
    h.add_devices([dev], now=t + 60)  # igual e recente: não repete
    dev.percentage = 59
    h.add_devices([dev], now=t + 120)
    assert [p[1] for p in h.series("bat:d1", 3600, now=t + 130)] == [60, 59]
    assert h.sparks()["bat:d1"] == [60, 59]


def test_history_battery_persists(tmp_path):
    path = tmp_path / "h.json"
    h = History(path)
    now = time.time()
    h.add_devices([Device("d1", "G522", DeviceKind.HEADSET, 60)], now=now - 100)
    h.save()
    again = History(path)
    assert [p[1] for p in again.series("bat:d1", 3600)] == [60]


def test_versions(monkeypatch):
    import kcode_pulse.updates as up

    monkeypatch.setattr(up, "REPO", "")
    assert parse_version("v0.10.2") == (0, 10, 2)
    assert is_newer("0.4.0", "0.3.0") and not is_newer("0.3.0", "0.3.0") and is_newer("1.0", "0.9.9")
    assert UpdateChecker("").info() == {"enabled": False}
    u = UpdateChecker("eu/kcode-pulse")
    u.latest = {"version": "99.0.0", "url": "https://github.com/eu/kcode-pulse/releases/tag/v99.0.0", "notes": ""}
    assert u.info()["available"] is True
