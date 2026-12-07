"""Nome e tipo escolhidos por aparelho e a carga cheia (98% ou mais) mostrada como 100%."""

from kcode_pulse.bluetooth import guess_kind
from kcode_pulse.models import Device, DeviceKind, is_full, shown_percentage
from test_v060 import tray_module  # noqa: F401 — fixture do pystray de mentira


def test_full_from_98_percent():
    assert is_full(98) and is_full(99) and is_full(100) and not is_full(97) and not is_full(None)
    assert shown_percentage(98) == 100 and shown_percentage(99) == 100 and shown_percentage(90) == 90
    assert shown_percentage(99, round_full=False) == 99
    assert shown_percentage(None) is None


def test_bluetooth_keyboard_names():
    for name in ("Keychron K2", "Logi POP Keys", "MX Mechanical Mini", "K780 Multi-Device", "Magic Keyboard"):
        assert guess_kind(name) == DeviceKind.KEYBOARD, name
    assert guess_kind("MX Vertical") == DeviceKind.MOUSE


def test_tray_uses_chosen_name_kind_and_full(tray_module):  # noqa: F811
    from kcode_pulse.settings import Settings

    tray, Icon = tray_module
    settings = Settings(theme="dark", names={"bt-1": "Teclado do trabalho"}, kinds={"bt-1": "keyboard"})
    mgr = tray.TrayManager(settings, on_refresh=lambda: None, on_quit=lambda: None)
    teclado = Device("bt-1", "BT5.0 Device", DeviceKind.OTHER, 98)
    teclado.extra["source"] = "bluetooth"
    mgr.update([teclado])
    shown = mgr._devices["bt-1"]
    assert (shown.name, shown.kind, shown.percentage) == ("Teclado do trabalho", DeviceKind.KEYBOARD, 100)
    assert teclado.name == "BT5.0 Device" and teclado.percentage == 98  # o registro guarda o original
    icon = next(i for i in Icon.instances if i.name == "kcode-pulse-bt-1")
    guid = icon.guid

    # voltar ao nome original vale na hora (redesenho), e o ícone continua o mesmo
    settings.names.clear()
    mgr.redraw()
    assert mgr._devices["bt-1"].name == "BT5.0 Device" and icon.guid == guid


def test_full_notification_at_98_charging(tray_module):  # noqa: F811
    from kcode_pulse.settings import Settings

    tray, Icon = tray_module
    mgr = tray.TrayManager(Settings(theme="dark"), on_refresh=lambda: None, on_quit=lambda: None)
    sent = []
    mgr.update([Device("dev0", "G522", DeviceKind.HEADSET, 80, charging=True)])
    icon = next(i for i in Icon.instances if i.name == "kcode-pulse-dev0")
    icon.notify = lambda text, title=None: sent.append(text)
    mgr.update([Device("dev0", "G522", DeviceKind.HEADSET, 99, charging=True)])
    assert sent == ["G522: carregado."]


def test_panel_set_name_and_kind(tmp_path, monkeypatch):
    from test_panel import make_api

    api, settings, registry = make_api(tmp_path, monkeypatch)
    dev = Device("bt-7", "BT Keyboard 3.0", DeviceKind.OTHER, 98)
    dev.extra["source"] = "bluetooth"
    api._registry.set_devices([dev], source="bluetooth")
    settings.glyphs["bt-7"] = "controle"

    st = api.set_name("bt-7", "  Teclado   do   notebook ")
    item = next(d for d in st["devices"] if d["id"] == "bt-7")
    assert item["name"] == "Teclado do notebook" and item["original_name"] == "BT Keyboard 3.0"
    assert item["percentage"] == 100

    st = api.set_kind("bt-7", "keyboard")
    item = next(d for d in st["devices"] if d["id"] == "bt-7")
    assert (item["kind"], item["kind_auto"]) == ("keyboard", "other")
    assert "bt-7" not in settings.glyphs  # o desenho de controle não serve para teclado
    assert {k["id"] for k in st["kinds"]} == {"keyboard", "mouse", "headset", "other"}

    api.set_glyph("bt-7", "wasd")
    assert settings.glyphs["bt-7"] == "wasd"  # vale o tipo escolhido, não o automático

    api.set_kind("bt-7", "roxo")  # inválido: ignora
    assert settings.kinds["bt-7"] == "keyboard"
    api.set_name("bt-7", "")
    api.set_kind("bt-7", "auto")
    item = next(d for d in api.state()["devices"] if d["id"] == "bt-7")
    assert (item["name"], item["kind"]) == ("BT Keyboard 3.0", "other")
    st = api.set_setting("round_full", False)
    assert next(d for d in st["devices"] if d["id"] == "bt-7")["percentage"] == 98
