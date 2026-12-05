"""Testes da 0.6.0: ícones com identidade fixa, Bluetooth (JBL e AirPods), atualização, tema."""

import hashlib
import json
import sys
import types

import pytest

from kcode_pulse import apple, bluetooth, updates
from kcode_pulse.models import Device, DeviceKind

# ---------------------------------------------------------------- ícones da bandeja


@pytest.fixture()
def tray_module(monkeypatch, tmp_path):
    class Icon:
        instances = []

        def __init__(self, name, icon=None, title=None, menu=None, **kwargs):
            self.name, self.title, self.menu, self._icon = name, title, menu, icon
            Icon.instances.append(self)

        icon = property(lambda self: self._icon, lambda self, v: setattr(self, "_icon", v))

        def run_detached(self, setup=None):
            pass

        def stop(self):
            pass

    class Menu:
        SEPARATOR = object()

        def __init__(self, *items):
            self.items = items

    class Item:
        def __init__(self, text, action, **kwargs):
            self.text, self.action = text, action

    fake = types.ModuleType("pystray")
    fake.Icon, fake.Menu, fake.MenuItem = Icon, Menu, Item
    monkeypatch.setitem(sys.modules, "pystray", fake)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    sys.modules.pop("kcode_pulse.tray", None)
    import kcode_pulse.tray as tray

    yield tray, Icon
    sys.modules.pop("kcode_pulse.tray", None)


def test_guid_is_stable_and_unique(tray_module):
    tray, _ = tray_module
    a = tray.icon_guid("device:mouse:g502 x plus", exe="C:/App/KCode Pulse.exe")
    assert a == tray.icon_guid("device:mouse:g502 x plus", exe="c:/app/kcode pulse.exe")  # igual a cada boot
    assert a != tray.icon_guid("device:keyboard:g915 x", exe="C:/App/KCode Pulse.exe")  # cada ícone o seu
    assert a != tray.icon_guid("device:mouse:g502 x plus", exe="C:/Python/pythonw.exe")  # outro executável


def test_tray_key_survives_ghub_renumbering(tray_module):
    tray, _ = tray_module
    first = Device("dev00000002", "G502 X PLUS", DeviceKind.MOUSE)
    after_boot = Device("dev00000000", "G502 X PLUS", DeviceKind.MOUSE)
    assert tray.tray_key(first) == tray.tray_key(after_boot)
    bt = Device("bt-123", "JBL Tune", DeviceKind.HEADSET)
    bt.extra["source"] = "bluetooth"
    assert tray.tray_key(bt) == "device:bt-123"


def test_each_icon_gets_its_own_guid_and_renamed_device_keeps_it(tray_module):
    from kcode_pulse.settings import Settings

    tray, Icon = tray_module
    settings = Settings(theme="dark")
    mgr = tray.TrayManager(settings, on_refresh=lambda: None, on_quit=lambda: None)
    devs = [Device("dev1", "G915 X", DeviceKind.KEYBOARD, 80), Device("dev2", "G502 X PLUS", DeviceKind.MOUSE, 70)]
    mgr.update(devs)
    icons = [i for i in Icon.instances if i.name.startswith("kcode-pulse-dev")]
    guids = {i.guid for i in icons}
    assert len(guids) == 2 and None not in guids
    settings.names["dev2"] = "Mouse"
    mgr.redraw()
    assert next(i for i in icons if i.name == "kcode-pulse-dev2").guid in guids


def test_device_without_battery_stays_out_of_the_tray(tray_module):
    from kcode_pulse.settings import Settings

    tray, Icon = tray_module
    mgr = tray.TrayManager(Settings(theme="dark"), on_refresh=lambda: None, on_quit=lambda: None)
    jbl = Device("bt-1", "JBL Tune 510BT", DeviceKind.HEADSET)
    jbl.extra.update(source="bluetooth", no_battery=True)
    mgr.update([jbl, Device("dev1", "G915 X", DeviceKind.KEYBOARD, 80)])
    assert [i.name for i in Icon.instances if i.name.startswith("kcode-pulse-")] == ["kcode-pulse-dev1"]


def test_menu_open_settings_opens_the_window(tray_module):
    from kcode_pulse.settings import Settings

    tray, _ = tray_module
    opened = []
    mgr = tray.TrayManager(
        Settings(), on_refresh=lambda: None, on_quit=lambda: None, on_open_panel=lambda tab=None: opened.append(tab)
    )
    item = next(i for i in mgr._menu("dev1").items if getattr(i, "text", "") == "Abrir configurações")
    item.action()
    assert opened == ["settings"]


# ---------------------------------------------------------------- Bluetooth

JBL_CONTAINER = "{5C1D6B2E-0000-1111-2222-333344445555}"


def _ps(devices, props):
    return json.dumps({"devices": devices, "props": props})


def test_battery_on_hands_free_child_node_is_found():
    """JBL e outros: a bateria fica no nó "Hands-Free" (classe Sistema), não no nó principal."""
    out = _ps(
        [
            {"name": "JBL Tune 510BT", "id": r"BTHENUM\DEV_001122334455\7&1", "cls": "Bluetooth", "status": "OK"},
            {"name": "JBL Tune 510BT Hands-Free", "id": r"BTHHFENUM\BTHHFPAUDIO\8&2", "cls": "System", "status": "OK"},
            {"name": "Avrcp Transport", "id": r"BTHENUM\{0000110E}_LOCALMFG\9&3", "cls": "Bluetooth", "status": "OK"},
            {"name": "Enumerador Bluetooth", "id": r"BTH\MS_BTHBRB\1", "cls": "Bluetooth", "status": "OK"},
        ],
        [
            {"id": r"BTHENUM\DEV_001122334455\7&1", "key": "DEVPKEY_Device_ContainerId", "data": JBL_CONTAINER},
            {"id": r"BTHHFENUM\BTHHFPAUDIO\8&2", "key": "DEVPKEY_Device_ContainerId", "data": JBL_CONTAINER[1:-1]},
            {"id": r"BTHHFENUM\BTHHFPAUDIO\8&2", "key": bluetooth.BATTERY_KEY, "data": "70"},
            {"id": r"BTHENUM\DEV_001122334455\7&1", "key": bluetooth.CONNECTED_KEY, "data": "True"},
        ],
    )
    devs = bluetooth.parse_output(out)
    assert len(devs) == 1
    jbl = devs[0]
    assert (jbl.name, jbl.kind, jbl.percentage, jbl.online) == ("JBL Tune 510BT", DeviceKind.HEADSET, 70, True)
    assert jbl.device_id == bluetooth.device_id(r"BTHENUM\DEV_001122334455\7&1")


def test_connected_device_without_battery_and_disconnected_ones():
    out = _ps(
        [
            {"name": "Fone X", "id": r"BTHENUM\DEV_AA\1", "cls": "Bluetooth", "status": "OK"},
            {"name": "Fone Y", "id": r"BTHENUM\DEV_BB\1", "cls": "Bluetooth", "status": "OK"},
            {"name": "Celular", "id": r"BTHENUM\DEV_CC\1", "cls": "Bluetooth", "status": "OK"},
        ],
        [
            {"id": r"BTHENUM\DEV_AA\1", "key": bluetooth.CONNECTED_KEY, "data": "True"},
            {"id": r"BTHENUM\DEV_BB\1", "key": bluetooth.CONNECTED_KEY, "data": "False"},
            {"id": r"BTHENUM\DEV_CC\1", "key": bluetooth.CONNECTED_KEY, "data": "True"},
        ],
    )
    chosen = bluetooth.select_devices(bluetooth.parse_output(out))
    assert [(d.name, d.percentage, d.extra.get("no_battery")) for d in chosen] == [("Fone X", None, True)]


def test_airpods_battery_comes_from_apple_advertisement():
    out = _ps(
        [{"name": "AirPods Pro de Ana", "id": r"BTHENUM\DEV_DD\1", "cls": "Bluetooth", "status": "OK"}],
        [{"id": r"BTHENUM\DEV_DD\1", "key": bluetooth.CONNECTED_KEY, "data": "True"}],
    )
    scanner = apple.AppleScanner()
    scanner.feed(bytes([0x07, 0x19, 0x01, 0x0E, 0x20, 0x20, 0x89, 0x45]), rssi=-50)
    devs = bluetooth.select_devices(bluetooth.parse_output(out), scanner)
    assert len(devs) == 1
    pods = devs[0]
    assert (pods.percentage, pods.online, pods.kind) == (80, True, DeviceKind.HEADSET)
    assert pods.extra["detail"] == "E 90% · D 80% · estojo 50%⚡"
    assert "no_battery" not in pods.extra


def test_old_powershell_format_still_parses():
    out = json.dumps({"name": "Xbox Controller", "id": "BTHLE\\DEV_1", "battery": 55, "status": "OK"})
    assert [(d.name, d.percentage) for d in bluetooth.parse_output(out)] == [("Xbox Controller", 55)]


def test_powershell_script_reads_child_nodes():
    assert "BTHHFENUM" in bluetooth.PS_SCRIPT and "ContainerId" in bluetooth.PS_SCRIPT
    assert bluetooth.guess_kind("JBL Flip 6") == DeviceKind.HEADSET
    assert bluetooth.guess_kind("DualSense Wireless Controller") == DeviceKind.OTHER


# ---------------------------------------------------------------- AirPods


def test_parse_proximity_both_orientations_and_missing_bud():
    p = apple.parse_proximity(bytes([0x07, 0x19, 0x01, 0x14, 0x20, 0x20, 0x89, 0x45]))
    assert (p.model, p.left, p.right, p.case, p.charging_case) == ("AirPods Pro (2ª geração)", 90, 80, 50, True)
    flipped = apple.parse_proximity(bytes([0x07, 0x19, 0x01, 0x14, 0x20, 0x00, 0x89, 0x15]))
    assert (flipped.left, flipped.right, flipped.charging_left, flipped.charging_right) == (80, 90, False, True)
    one = apple.parse_proximity(bytes([0x07, 0x19, 0x01, 0x0F, 0x20, 0x20, 0xF6, 0x0F]))
    assert (one.left, one.right, one.case, one.percentage) == (60, None, None, 60)
    assert apple.parse_proximity(bytes([0x10, 0x05, 0x01])) is None  # outro tipo de anúncio da Apple
    assert apple.parse_proximity(bytes([0x07, 0x19, 0x01, 0x0E, 0x20, 0x20, 0xFF, 0x0F])) is None


def test_scanner_ignores_far_away_airpods():
    s = apple.AppleScanner()
    s.feed(bytes([0x07, 0x19, 0x01, 0x0E, 0x20, 0x20, 0x55, 0x05]), rssi=-90)
    assert s.reading() is None
    s.feed(bytes([0x07, 0x19, 0x01, 0x0E, 0x20, 0x20, 0x55, 0x05]), rssi=-55)
    assert s.reading().percentage == 50


# ---------------------------------------------------------------- atualização

SETUP = b"instalador de mentira"
RELEASE = {
    "tag_name": "v9.9.9",
    "html_url": "https://github.com/eu/kcode-pulse/releases/tag/v9.9.9",
    "name": "v9.9.9",
    "assets": [
        {"name": "KCodePulse-9.9.9-setup.exe", "browser_download_url": "https://x/setup.exe", "size": len(SETUP)},
        {"name": "KCodePulse-9.9.9-portatil.zip", "browser_download_url": "https://x/p.zip", "size": 1},
        {"name": "SHA256SUMS.txt", "browser_download_url": "https://x/sums", "size": 1},
    ],
}


def _fake_fetch(sums_hash):
    def fetch(url):
        if url.endswith("/releases/latest"):
            return json.dumps(RELEASE).encode()
        if url == "https://x/sums":
            return f"{sums_hash}  KCodePulse-9.9.9-setup.exe\nabc  outro\n".encode()
        if url == "https://x/setup.exe":
            return SETUP
        raise AssertionError(url)

    return fetch


def test_release_parsing_and_sums():
    rel = updates.parse_release(RELEASE, "eu/kcode-pulse")
    assert rel["version"] == "9.9.9" and rel["setup"]["name"] == "KCodePulse-9.9.9-setup.exe"
    assert rel["sums"] == "https://x/sums"
    h = "a" * 64
    assert updates.parse_sums(f"{h}  arquivo.exe\n{h.upper()} *outro.zip\nlixo") == {"arquivo.exe": h, "outro.zip": h}


def test_download_checks_sha256(tmp_path):
    u = updates.UpdateChecker("eu/kcode-pulse")
    u._fetch = _fake_fetch(hashlib.sha256(SETUP).hexdigest())
    u.check_once()
    path = u.download(tmp_path)
    assert path.read_bytes() == SETUP

    bad = updates.UpdateChecker("eu/kcode-pulse")
    bad._fetch = _fake_fetch("0" * 64)
    bad.check_once()
    with pytest.raises(RuntimeError, match="não confere"):
        bad.download(tmp_path / "b")
    assert not (tmp_path / "b" / "KCodePulse-9.9.9-setup.exe").exists()


def test_portable_copy_is_not_installable(monkeypatch):
    u = updates.UpdateChecker("eu/kcode-pulse")
    u._fetch = _fake_fetch("0" * 64)
    u.check_once()
    info = u.info()
    assert info["available"] and info["installable"] is False  # rodando pelo código: abre a página
    assert u.install() is False
    monkeypatch.setattr(updates, "install_dir", lambda: "C:/Programs/KCode Pulse")
    assert u.info()["installable"] is True


def test_install_runs_silent_installer_and_quits(monkeypatch, tmp_path):
    ran, quit_called = [], []
    monkeypatch.setattr(updates, "install_dir", lambda: tmp_path)
    monkeypatch.setattr(updates, "downloads_dir", lambda: tmp_path / "dl")
    monkeypatch.setattr(updates, "run_installer", lambda p: ran.append(p))
    monkeypatch.setattr(updates.time, "sleep", lambda s: None)
    u = updates.UpdateChecker("eu/kcode-pulse", on_quit=lambda: quit_called.append(1))
    u._fetch = _fake_fetch(hashlib.sha256(SETUP).hexdigest())
    u.check_once()
    u._install_safely()
    assert ran and ran[0].name == "KCodePulse-9.9.9-setup.exe" and quit_called == [1]
    assert u.state == "installing" and not u.error


def test_check_error_is_reported():
    u = updates.UpdateChecker("eu/kcode-pulse")

    def boom(url):
        raise OSError("sem internet")

    u._fetch = boom
    u._check_safely()
    assert u.info()["state"] == "error" and "sem internet" in u.info()["error"]


# ---------------------------------------------------------------- janela


def test_ui_theme_setting_and_update_buttons(tmp_path, monkeypatch):
    from test_panel import make_api

    api, settings, _ = make_api(tmp_path, monkeypatch)
    assert api.set_setting("ui_theme", "light")["settings"]["ui_theme"] == "light"
    assert api.set_setting("ui_theme", "roxo")["settings"]["ui_theme"] == "light"

    class FakeUpdater:
        calls = []

        def info(self):
            return {"enabled": True}

        def check_now(self):
            self.calls.append("check")

        def install(self):
            self.calls.append("install")

    api._updater = FakeUpdater()
    api.check_updates()
    api.install_update()
    assert FakeUpdater.calls == ["check", "install"]


def test_state_reports_devices_without_battery(tmp_path, monkeypatch):
    from test_panel import make_api

    api, _, _ = make_api(tmp_path, monkeypatch)
    dev = Device("bt-9", "Fone X", DeviceKind.HEADSET)
    dev.extra.update(source="bluetooth", no_battery=True, detail="E 90%")
    api._registry.set_devices([dev], source="bluetooth")
    item = next(d for d in api.state()["devices"] if d["id"] == "bt-9")
    assert item["no_battery"] is True and item["detail"] == "E 90%"


# ---------------------------------------------------------------- App (montagem)


def test_app_wires_sources_tray_and_quit(tray_module, monkeypatch):
    import kcode_pulse.app as app_mod
    from kcode_pulse.settings import Settings

    monkeypatch.setattr(app_mod, "window_available", lambda: False)
    app = app_mod.App(Settings(sources={"ghub": True, "bluetooth": False}), tray_only=True)
    assert app.has_window is False and app.tray.on_open_panel is None
    assert app.bluetooth.enabled is False
    info = {s["id"]: s for s in app.sources_info()}
    assert info["bluetooth"]["status"] == "desligado" and info["ghub"]["enabled"] is True

    # um aparelho novo no registro chega na bandeja
    app.registry.set_devices([Device("dev1", "G915 X", DeviceKind.KEYBOARD, 80)])
    _, Icon = tray_module
    assert any(i.name == "kcode-pulse-dev1" for i in Icon.instances)

    app.set_source("bluetooth", True)
    assert app.bluetooth.enabled is True
    app.request_quit()
    assert app._done.is_set()
