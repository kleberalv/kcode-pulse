from kcode_pulse.ghub import DeviceRegistry
from kcode_pulse.models import Device, DeviceKind
from kcode_pulse.panel import Api
from kcode_pulse.sensors import Provider, Reading, SensorHub
from kcode_pulse.settings import Settings


class Fake(Provider):
    name = "fake"

    def read(self):
        return [Reading("gpu.temp", "gpu", "Temperatura", 55, "°C", warn=80, crit=88)]


def make_api(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    settings = Settings()
    registry = DeviceRegistry()
    registry.set_devices(
        [
            Device("d1", "G522 Gaming Headset", DeviceKind.HEADSET),
            Device("d2", "G502 X PLUS", DeviceKind.MOUSE),
        ]
    )
    registry.update_battery("d1", 60, False)
    hub = SensorHub([Fake()])
    hub.poll_once()
    calls = {"pin": [], "hide": [], "changed": 0, "refresh": 0}

    def on_pin(i, v):
        calls["pin"].append((i, v))
        (settings.pinned.append(i) if v else settings.pinned.remove(i))

    def on_changed():
        calls["changed"] += 1

    def on_refresh():
        calls["refresh"] += 1

    api = Api(
        settings,
        registry,
        hub,
        get_ghub_status=lambda: (True, "conectado ao G HUB"),
        on_refresh=on_refresh,
        on_pin=on_pin,
        on_hide=lambda i, v: calls["hide"].append((i, v)),
        on_settings_changed=on_changed,
        on_quit=lambda: None,
    )
    api._startup_cache = {"enabled": False, "elevated": False}
    return api, settings, calls


def test_state_shape(tmp_path, monkeypatch):
    api, _settings, _calls = make_api(tmp_path, monkeypatch)
    s = api.state()
    assert s["app"]["name"] == "KCode Pulse" and "<svg" in s["app"]["logo"]
    assert s["ghub"]["connected"] is True
    assert [d["kind"] for d in s["devices"]] == ["mouse", "headset"]  # mouse antes do fone
    head = next(d for d in s["devices"] if d["id"] == "d1")
    assert head["percentage"] == 60 and head["online"] is True
    assert s["sensors"][0]["id"] == "gpu.temp" and s["sensors"][0]["pinned"] is False
    assert s["settings"]["low_threshold"] == 20


def test_pin_and_settings_validation(tmp_path, monkeypatch):
    api, settings, calls = make_api(tmp_path, monkeypatch)
    s = api.pin("gpu.temp", True)
    assert s["sensors"][0]["pinned"] is True and calls["pin"] == [("gpu.temp", True)]
    api.set_setting("low_threshold", "200")
    assert settings.low_threshold == 50  # limitado
    api.set_setting("icon_style", "qualquer")
    assert settings.icon_style == "canto"  # valor inválido ignorado (fica o padrão)
    api.set_setting("icon_style", "porcentagem")
    assert settings.icon_style == "porcentagem"
    api.set_setting("hidden", ["x"])  # não editável pela janela
    assert settings.hidden == []
    assert calls["changed"] == 2
    api.refresh()
    assert calls["refresh"] == 1


def test_api_exposes_no_public_objects(tmp_path, monkeypatch):
    # o pywebview expõe ao JS todo atributo público; só métodos podem ser públicos
    api, _s, _c = make_api(tmp_path, monkeypatch)
    public = [k for k in vars(api) if not k.startswith("_")]
    assert public == []


def test_sources_and_temp_alert(tmp_path, monkeypatch):
    api, settings, _calls = make_api(tmp_path, monkeypatch)
    toggled = []
    api._on_source = lambda n, e: toggled.append((n, e))
    api.set_source("bluetooth", False)
    assert settings.sources["bluetooth"] is False and toggled == [("bluetooth", False)]
    api.set_source("inexistente", True)
    assert toggled == [("bluetooth", False)]
    api.set_setting("temp_alert", 30)
    assert settings.temp_alert == 60  # mínimo
    api.set_setting("temp_alert", 0)
    assert settings.temp_alert == 0  # desligado


def test_glyph_choice_and_catalog(tmp_path, monkeypatch):
    api, settings, calls = make_api(tmp_path, monkeypatch)
    api.set_glyph("d2", "gamer")
    assert settings.glyphs["d2"] == "gamer"
    api.set_glyph("d2", "nao-existe")
    assert settings.glyphs["d2"] == "halo"
    cat = api.glyph_catalog()
    assert {"headset", "mouse", "keyboard", "other"} <= set(cat)
    assert all(item["png"] for item in cat["mouse"])
    s = api.state()
    assert next(d for d in s["devices"] if d["id"] == "d2")["glyph"] == "halo"
    assert "sparks" in s and "hotkey" in s and "update" in s


def test_ring_and_number_never_both_off(tmp_path, monkeypatch):
    api, settings, _calls = make_api(tmp_path, monkeypatch)
    assert settings.show_ring is True and settings.show_number is False
    api.set_setting("show_number", True)
    api.set_setting("show_ring", False)
    assert (settings.show_ring, settings.show_number) == (False, True)
    api.set_setting("show_number", False)
    assert settings.show_ring is True  # religou o círculo
