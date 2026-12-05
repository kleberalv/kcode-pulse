import json

from kcode_pulse.ghub import (
    DeviceRegistry,
    battery_path,
    is_battery_message,
    parse_battery,
    parse_device_list,
    parse_message,
    request,
)
from kcode_pulse.models import DeviceKind

DEVICE_LIST = {
    "deviceInfos": [
        {
            "id": "dev00000001",
            "extendedDisplayName": "G915 X LIGHTSPEED TKL",
            "deviceType": "KEYBOARD",
            "capabilities": {"hasBatteryStatus": True},
        },
        {
            "id": "dev00000002",
            "extendedDisplayName": "G502 X PLUS",
            "deviceType": "mouse",
            "capabilities": {"hasBatteryStatus": True},
        },
        {
            "id": "dev00000003",
            "displayName": "G522",
            "deviceType": "headset",
            "capabilities": {"hasBatteryStatus": True},
        },
        {
            "id": "dev00000004",
            "extendedDisplayName": "Receptor com fio",
            "deviceType": "keyboard",
            "capabilities": {"hasBatteryStatus": False},
        },
    ]
}


def test_request_is_ghub_json():
    assert json.loads(request("GET", "/devices/list")) == {"msgId": "", "verb": "GET", "path": "/devices/list"}
    assert battery_path("dev1") == "/battery/dev1/state"


def test_parse_device_list_keeps_only_battery_devices():
    devices = parse_device_list(DEVICE_LIST)
    assert [d.device_id for d in devices] == ["dev00000001", "dev00000002", "dev00000003"]
    assert [d.kind for d in devices] == [DeviceKind.KEYBOARD, DeviceKind.MOUSE, DeviceKind.HEADSET]
    assert devices[2].name == "G522"


def test_parse_device_list_tolerates_garbage():
    assert parse_device_list(None) == []
    assert parse_device_list({"deviceInfos": [None, {"capabilities": {"hasBatteryStatus": True}}]}) == []


def test_parse_battery_from_changed_event():
    payload = {"deviceId": "dev00000003", "percentage": 60, "charging": False, "mileage": 12.5}
    assert parse_battery(payload) == ("dev00000003", 60, False)


def test_parse_battery_takes_id_from_path_and_clamps():
    assert parse_battery({"percentage": 104.6, "charging": True}, "/battery/dev9/state") == ("dev9", 100, True)
    assert parse_battery({"percentage": "x"}, "/battery/dev9/state") is None
    assert parse_battery({"charging": True}, "/battery/dev9/state") is None


def test_is_battery_message():
    assert is_battery_message("/battery/state/changed")
    assert is_battery_message("/battery/dev00000001/state")
    assert not is_battery_message("/devices/list")


def test_parse_message_rejects_non_objects():
    assert parse_message("[1,2]") is None
    assert parse_message("not json") is None
    assert parse_message('{"path": "/x"}') == {"path": "/x"}


def test_registry_keeps_last_reading_and_notifies():
    registry = DeviceRegistry()
    seen = []
    registry.subscribe(lambda snap: seen.append([(d.device_id, d.percentage) for d in snap]))
    registry.set_devices(parse_device_list(DEVICE_LIST))
    assert registry.update_battery("dev00000002", 49, False) is True
    assert registry.update_battery("dev00000002", 49, False) is False  # sem mudança, sem aviso
    assert registry.update_battery("desconhecido", 10, False) is False
    registry.set_devices(parse_device_list(DEVICE_LIST))  # nova lista mantém a leitura
    assert dict(seen[-1])["dev00000002"] == 49


def test_registry_offline():
    registry = DeviceRegistry()
    registry.set_devices(parse_device_list(DEVICE_LIST))
    registry.update_battery("dev00000001", 81, False)
    registry.mark_all_offline()
    snap = {d.device_id: d for d in registry.snapshot()}
    assert snap["dev00000001"].online is False
    assert "desligado" in snap["dev00000001"].tooltip()


def test_mark_offline_only_emits_on_change():
    from kcode_pulse.ghub import DeviceRegistry
    from kcode_pulse.models import Device, DeviceKind

    reg = DeviceRegistry()
    reg.set_devices([Device("d", "G522", DeviceKind.HEADSET)])
    reg.update_battery("d", 60, False)
    events = []
    reg.subscribe(events.append)
    reg.mark_offline("d")
    reg.mark_offline("d")
    assert len(events) == 1 and events[0][0].online is False


def test_profile_and_dpi_parsing():
    from kcode_pulse.ghub import parse_applications, parse_dpi, parse_profiles

    profiles = parse_profiles({"profiles": [{"id": "p1", "name": "Arco-íris", "applicationId": "a1"}]})
    assert profiles == {"p1": ("Arco-íris", "a1")}
    apps = parse_applications({"applications": [{"applicationId": "a1", "name": "APPLICATION_NAME_DESKTOP"}]})
    assert apps == {"a1": "Área de trabalho"}
    assert parse_dpi({"deviceId": "d", "dpi": 1500, "dpiIndex": 3, "shifted": False}) == {
        "dpi": 1500,
        "index": 3,
        "shifted": False,
    }
    assert parse_dpi({}) is None


def test_dpi_goes_to_tooltip_and_survives_list_refresh():
    from kcode_pulse.ghub import DeviceRegistry
    from kcode_pulse.models import Device, DeviceKind

    reg = DeviceRegistry()
    reg.set_devices([Device("m", "G502", DeviceKind.MOUSE)])
    reg.update_battery("m", 80, False)
    reg.set_extra("m", "dpi", {"dpi": 1500, "index": 3, "shifted": False})
    reg.set_devices([Device("m", "G502", DeviceKind.MOUSE)])
    d = reg.snapshot()[0]
    assert d.extra["dpi"]["dpi"] == 1500
    assert d.tooltip() == "G502 — 80% · 1500 DPI"
