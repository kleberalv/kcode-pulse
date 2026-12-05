"""Testa a lógica da bandeja com um pystray de mentira (roda em qualquer sistema)."""

import sys
import types

import pytest


class _FakeIcon:
    instances = []

    def __init__(self, name, icon=None, title=None, menu=None, **kwargs):
        self.name, self.title, self.menu = name, title, menu
        self._icon = icon
        self.notifications = []
        self.running = False
        self.stopped = False
        _FakeIcon.instances.append(self)

    @property
    def icon(self):
        return self._icon

    @icon.setter
    def icon(self, value):
        self._icon = value

    def run_detached(self, setup=None):
        self.running = True

    def stop(self):
        self.stopped = True

    def notify(self, message, title=None):
        self.notifications.append(message)


class _FakeMenu:
    SEPARATOR = object()

    def __init__(self, *items):
        self.items = items


class _FakeItem:
    def __init__(self, text, action, **kwargs):
        self.text, self.action, self.kwargs = text, action, kwargs


@pytest.fixture()
def tray_module(monkeypatch, tmp_path):
    fake = types.ModuleType("pystray")
    fake.Icon, fake.Menu, fake.MenuItem = _FakeIcon, _FakeMenu, _FakeItem
    monkeypatch.setitem(sys.modules, "pystray", fake)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    sys.modules.pop("kcode_pulse.tray", None)
    import kcode_pulse.tray as tray

    _FakeIcon.instances.clear()
    yield tray
    sys.modules.pop("kcode_pulse.tray", None)


def _devices():
    from kcode_pulse.models import Device, DeviceKind

    return [
        Device("dev3", "G522", DeviceKind.HEADSET, 60),
        Device("dev1", "G915 X", DeviceKind.KEYBOARD, 81),
        Device("dev2", "G502 X PLUS", DeviceKind.MOUSE, 49),
    ]


def test_one_icon_per_device_in_kind_order(tray_module):
    from kcode_pulse.settings import Settings

    mgr = tray_module.TrayManager(Settings(theme="dark"), on_refresh=lambda: None, on_quit=lambda: None)
    mgr.update([])
    status = _FakeIcon.instances[0]
    assert status.name == "kcode-pulse-status" and status.running

    mgr.update(_devices())
    names = [i.name for i in _FakeIcon.instances[1:]]
    assert names == ["kcode-pulse-dev1", "kcode-pulse-dev2", "kcode-pulse-dev3"]  # teclado, mouse, fone
    assert status.stopped  # o ícone de status some quando os aparelhos aparecem
    assert _FakeIcon.instances[3].title == "G522 — 60%"
    assert _FakeIcon.instances[3]._ico_images[0].size == (64, 64)


def test_hidden_devices_and_short_names(tray_module):
    from kcode_pulse.settings import Settings

    settings = Settings(theme="light", hidden=["dev2"], names={"dev3": "Fone"})
    mgr = tray_module.TrayManager(settings, on_refresh=lambda: None, on_quit=lambda: None)
    mgr.update(_devices())
    titles = [i.title for i in _FakeIcon.instances if i.name != "kcode-pulse-status"]
    assert titles == ["G915 X — 81%", "Fone — 60%"]


def test_low_battery_notification_once(tray_module):
    from kcode_pulse.settings import Settings

    mgr = tray_module.TrayManager(Settings(theme="dark"), on_refresh=lambda: None, on_quit=lambda: None)
    devs = _devices()
    mgr.update(devs)
    mouse_icon = next(i for i in _FakeIcon.instances if i.name == "kcode-pulse-dev2")
    devs[2].percentage = 19
    mgr.update(devs)
    devs[2].percentage = 18
    mgr.update(devs)
    assert len(mouse_icon.notifications) == 1
    assert "19%" in mouse_icon.notifications[0]


def test_pinned_sensor_icons(tray_module):
    from kcode_pulse.sensors import Reading, SensorSnapshot
    from kcode_pulse.settings import Settings

    settings = Settings(theme="dark", pinned=["gpu.temp"])
    mgr = tray_module.TrayManager(settings, on_refresh=lambda: None, on_quit=lambda: None, on_open_panel=lambda: None)
    snap = SensorSnapshot([Reading("gpu.temp", "gpu", "Temperatura", 61, "°C", warn=80, crit=88)])
    mgr.update_sensors(snap)
    icon = next(i for i in _FakeIcon.instances if i.name == "kcode-pulse-sensor-gpu.temp")
    assert icon.title == "Placa de vídeo temperatura: 61°C"
    first_images = icon._ico_images

    mgr.update_sensors(snap)  # mesmo valor: não redesenha
    assert icon._ico_images is first_images

    mgr.pin("cpu.load", True)
    assert "cpu.load" in settings.pinned
    assert any(i.name == "kcode-pulse-sensor-cpu.load" for i in _FakeIcon.instances)

    mgr.pin("gpu.temp", False)
    assert icon.stopped and settings.pinned == ["cpu.load"]


def test_open_panel_is_default_action(tray_module):
    from kcode_pulse.settings import Settings

    opened = []
    mgr = tray_module.TrayManager(
        Settings(theme="dark"), on_refresh=lambda: None, on_quit=lambda: None, on_open_panel=lambda: opened.append(1)
    )
    mgr.update(_devices())
    menu = _FakeIcon.instances[-1].menu
    default = [it for it in menu.items if isinstance(it, _FakeItem) and it.kwargs.get("default")]
    assert len(default) == 1 and default[0].text == "Abrir KCode Pulse"
    default[0].action()
    assert opened == [1]


def test_unhide_device(tray_module):
    from kcode_pulse.settings import Settings

    settings = Settings(theme="dark", hidden=["dev2"])
    mgr = tray_module.TrayManager(settings, on_refresh=lambda: None, on_quit=lambda: None)
    mgr.update(_devices())
    assert not any(i.name == "kcode-pulse-dev2" for i in _FakeIcon.instances)
    mgr.set_hidden("dev2", False)
    assert any(i.name == "kcode-pulse-dev2" and not i.stopped for i in _FakeIcon.instances)
